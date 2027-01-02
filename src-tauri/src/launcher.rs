use crate::process::Process;
use serde::Serialize;
use std::{
    env,
    fs::{self, File, OpenOptions},
    path::{Path, PathBuf},
    process::Command,
    sync::{
        atomic::{AtomicBool, Ordering},
        mpsc::RecvTimeoutError,
        Arc, Mutex,
    },
    thread,
    time::{Duration, Instant},
};
use tauri::Url;

const PYTHON: &str = "3.12";
const PORT: u16 = 8796;
const PENDING: &str = ".moongen-installing";
const STUDIO_FILES: &[&str] = &[
    "setup_moongen.py",
    "server.py",
    "requirements.txt",
    "model_files.py",
    "index.html",
    "ui.js",
    "updates.js",
    "ui.css",
    "brand/cow.svg",
    "brand/moontools.js",
    "brand/moontools.css",
    "brand/mark.svg",
    "brand/wordmark.svg",
];
type Result<T> = std::result::Result<T, &'static str>;

#[derive(Clone, Serialize)]
pub struct View {
    pub screen: &'static str,
    pub step: &'static str,
    reason: &'static str,
    pub cpu: bool,
    nvidia: bool,
    pub installing: bool,
    pub transferred: u64,
    folder: String,
    short_folder: String,
    free_gb: Option<u64>,
    pub studio: Option<Url>,
}

pub struct Launcher {
    root: PathBuf,
    home: PathBuf,
    port: u16,
    _lock: Option<File>,
    pub view: Mutex<View>,
    child: Mutex<Option<Process>>,
    cancel: AtomicBool,
    closed: AtomicBool,
}

fn nvidia_present() -> bool {
    #[cfg(windows)]
    return env::var_os("SystemRoot")
        .map(|p| PathBuf::from(p).join("System32/nvcuda.dll").is_file())
        .unwrap_or(false);
    #[cfg(not(windows))]
    {
        Path::new("/proc/driver/nvidia/version").exists() && Path::new("/dev/nvidiactl").exists()
    }
}

fn free_gb(path: &Path) -> Option<u64> {
    #[cfg(unix)]
    {
        use std::{ffi::CString, os::unix::ffi::OsStrExt};
        let name = CString::new(path.as_os_str().as_bytes()).ok()?;
        // SAFETY: statvfs fills the output struct on success only.
        unsafe {
            let mut st = std::mem::MaybeUninit::uninit();
            if libc::statvfs(name.as_ptr(), st.as_mut_ptr()) != 0 {
                return None;
            }
            let st = st.assume_init();
            Some(st.f_bavail.saturating_mul(st.f_frsize) / 1_000_000_000)
        }
    }
    #[cfg(windows)]
    {
        use std::os::windows::ffi::OsStrExt;
        use windows_sys::Win32::Storage::FileSystem::GetDiskFreeSpaceExW;
        let name: Vec<_> = path.as_os_str().encode_wide().chain(Some(0)).collect();
        let mut bytes = 0;
        // SAFETY: name is NUL terminated and bytes points to a local u64.
        let ok = unsafe {
            GetDiskFreeSpaceExW(
                name.as_ptr(),
                &mut bytes,
                std::ptr::null_mut(),
                std::ptr::null_mut(),
            )
        };
        (ok != 0).then_some(bytes / 1_000_000_000)
    }
}

fn lock_folder(home: &Path) -> Result<File> {
    fs::create_dir_all(home).map_err(|_| "storage")?;
    let mut options = OpenOptions::new();
    options.write(true).create(true).truncate(false);
    #[cfg(windows)]
    {
        use std::os::windows::fs::OpenOptionsExt;
        options.share_mode(0);
    }
    let lock = options.open(home.join(".moongen.lock")).map_err(|e| {
        if cfg!(windows) && e.raw_os_error() == Some(32) {
            "busy"
        } else {
            "storage"
        }
    })?;
    #[cfg(unix)]
    {
        use std::os::fd::AsRawFd;
        // SAFETY: the lock belongs to this open file and is released on close.
        if unsafe { libc::flock(lock.as_raw_fd(), libc::LOCK_EX | libc::LOCK_NB) } != 0 {
            return Err(
                if std::io::Error::last_os_error().kind() == std::io::ErrorKind::WouldBlock {
                    "busy"
                } else {
                    "storage"
                },
            );
        }
    }
    Ok(lock)
}

// Upgrading in place keeps the browser installation's library and environment.
// Clean installations can replace the entire app without losing either.
pub fn data_home(root: &Path, default: PathBuf) -> PathBuf {
    if [
        ".venv/pyvenv.cfg",
        "out/settings.json",
        "out/log.jsonl",
        "gallery/gallery.json",
    ]
    .iter()
    .any(|name| root.join(name).is_file())
    {
        root.to_owned()
    } else {
        default
    }
}

fn launch_url(line: &str, port: u16) -> Option<Url> {
    let raw = line.strip_prefix("MOONGEN_URL ")?;
    let prefix = format!("http://127.0.0.1:{port}/");
    let key = raw.strip_prefix(&prefix)?.strip_suffix('/')?;
    if key.len() != 32 || !key.bytes().all(|b| b.is_ascii_hexdigit()) {
        return None;
    }
    Url::parse(raw).ok()
}

#[derive(PartialEq, Clone, Copy)]
enum Task {
    Python,
    Find,
    Setup,
    Check,
    Studio,
}

impl Launcher {
    pub fn new(root: PathBuf, default: PathBuf) -> Arc<Self> {
        let home = env::var_os("MOONGEN_HOME")
            .map(PathBuf::from)
            .filter(|p| p.is_absolute())
            .unwrap_or_else(|| data_home(&root, default));
        let port = env::var("MOONGEN_DESKTOP_PORT")
            .ok()
            .and_then(|s| s.parse::<u16>().ok())
            .filter(|p| *p > 0)
            .unwrap_or(PORT);
        let launcher = Self::at(root, home, port);
        if env::args_os().skip(1).any(|arg| arg == "--setup") {
            let mut view = launcher.view.lock().unwrap();
            if view.screen == "checking" {
                view.screen = "options";
                view.reason = "manual";
            }
        }
        launcher
    }

    fn at(root: PathBuf, home: PathBuf, port: u16) -> Arc<Self> {
        let lock = lock_folder(&home);
        let nvidia = nvidia_present();
        let valid = STUDIO_FILES.iter().all(|file| root.join(file).is_file());
        let pending = fs::read_to_string(home.join(PENDING)).ok();
        let installed = pending.is_none() && home.join(".venv/pyvenv.cfg").is_file();
        let cpu = if let Some(device) = &pending {
            device == "cpu"
        } else if installed {
            home.join(".venv/moongen-cpu").exists()
        } else {
            !nvidia
        };
        let reason = if !valid {
            "missing"
        } else {
            lock.as_ref().err().copied().unwrap_or("")
        };
        let short_folder = env::var_os(if cfg!(windows) { "USERPROFILE" } else { "HOME" })
            .and_then(|parent| home.strip_prefix(parent).ok())
            .map(|suffix| Path::new(if cfg!(windows) { "%USERPROFILE%" } else { "~" }).join(suffix))
            .unwrap_or_else(|| home.clone());
        let view = View {
            screen: if !reason.is_empty() {
                "blocked"
            } else if installed {
                "checking"
            } else {
                "options"
            },
            step: "verify",
            reason: if reason.is_empty() && pending.is_some() {
                "cancelled"
            } else {
                reason
            },
            cpu,
            nvidia,
            installing: false,
            transferred: 0,
            folder: home.display().to_string(),
            short_folder: short_folder.display().to_string(),
            free_gb: free_gb(&home),
            studio: None,
        };
        Arc::new(Self {
            root,
            home,
            port,
            _lock: lock.ok(),
            view: Mutex::new(view),
            child: Mutex::new(None),
            cancel: AtomicBool::new(false),
            closed: AtomicBool::new(false),
        })
    }

    pub fn check_existing(self: &Arc<Self>) {
        if self.view.lock().unwrap().screen == "checking" {
            self.spawn(false);
        }
    }

    pub fn begin(self: &Arc<Self>, cpu: bool) -> Result<()> {
        let mut v = self.view.lock().unwrap();
        if !matches!(v.screen, "options" | "error") {
            return Err("Setup is already active or unavailable.");
        }
        v.screen = "working";
        v.step = "python";
        v.installing = true;
        v.cpu = cpu;
        v.reason = "";
        v.transferred = 0;
        self.cancel.store(false, Ordering::Release);
        drop(v);
        self.spawn(true);
        Ok(())
    }

    pub fn stop_setup(&self) {
        let mut v = self.view.lock().unwrap();
        if v.installing && v.screen == "working" {
            v.screen = "stopping";
            self.cancel.store(true, Ordering::Release);
        }
    }

    pub fn close(&self) {
        self.closed.store(true, Ordering::Release);
        self.child.lock().unwrap().take();
    }

    fn stopped(&self) -> bool {
        self.cancel.load(Ordering::Acquire) || self.closed.load(Ordering::Acquire)
    }

    fn spawn(self: &Arc<Self>, install: bool) {
        let me = Arc::clone(self);
        thread::spawn(move || {
            let result = me.prepare(install);
            if result.is_err() || me.stopped() {
                me.child.lock().unwrap().take();
            }
            let mut v = me.view.lock().unwrap();
            v.installing = false;
            if me.stopped() {
                v.screen = "options";
                v.reason = "cancelled";
                v.free_gb = free_gb(&me.home);
                return;
            }
            match result {
                Ok(url) => {
                    v.studio = Some(url);
                    v.screen = "ready";
                }
                Err(reason) => {
                    v.reason = reason;
                    v.free_gb = free_gb(&me.home);
                    if reason == "cuda_missing" {
                        v.cpu = true;
                    }
                    v.screen = if matches!(reason, "port_busy" | "missing" | "startup" | "storage")
                    {
                        "blocked"
                    } else {
                        "error"
                    };
                }
            }
        });
    }

    fn command(&self, exe: &Path) -> Command {
        let mut cmd = Command::new(exe);
        cmd.current_dir(&self.root)
            .env("MOONGEN_HOME", &self.home)
            .env("MOONGEN_DESKTOP", "1")
            .env("MOONGEN_PORT", self.port.to_string())
            .env("UV_PYTHON_INSTALL_DIR", self.home.join("python"))
            .env("PYTHONNOUSERSITE", "1")
            .env("PYTHONUTF8", "1")
            .env("HF_HUB_DISABLE_TELEMETRY", "1")
            .env("PIP_NO_INPUT", "1")
            .env_remove("PIP_TARGET")
            .env_remove("PIP_PREFIX")
            .env_remove("PIP_ROOT")
            .env_remove("PIP_USER")
            .env_remove("PYTHONHOME")
            .env_remove("PYTHONPATH")
            .env_remove("VIRTUAL_ENV")
            .env_remove("MOONGEN_CPU")
            .env_remove("BREED_CPU");
        cmd
    }

    fn prepare(&self, install: bool) -> Result<Url> {
        let python = self.home.join(if cfg!(windows) {
            ".venv/Scripts/python.exe"
        } else {
            ".venv/bin/python"
        });
        if install {
            let uv = self.root.join(if cfg!(windows) {
                "runtime/uv.exe"
            } else {
                "runtime/uv"
            });
            if !uv.is_file() {
                return Err("missing");
            }
            // A half-created venv must not look like a working installation on restart.
            let cpu = self.view.lock().unwrap().cpu;
            fs::write(self.home.join(PENDING), if cpu { "cpu" } else { "gpu" })
                .map_err(|_| "storage")?;
            self.run(
                self.command(&uv).args([
                    "python",
                    "install",
                    "--no-config",
                    "--no-bin",
                    "--no-registry",
                    "--no-progress",
                    PYTHON,
                ]),
                Task::Python,
            )?;
            let found = self.run(
                self.command(&uv).args([
                    "python",
                    "find",
                    "--managed-python",
                    "--no-config",
                    "--system",
                    "--no-project",
                    "--offline",
                    PYTHON,
                ]),
                Task::Find,
            )?;
            let interpreter = PathBuf::from(found);
            let managed = self
                .home
                .join("python")
                .canonicalize()
                .map_err(|_| "python")?;
            if !interpreter.is_absolute()
                || !interpreter
                    .canonicalize()
                    .is_ok_and(|path| path.starts_with(managed))
                || !interpreter.is_file()
            {
                return Err("python");
            }
            let mut setup = self.command(&interpreter);
            setup.args(["-u", "-s", "setup_moongen.py"]);
            if cpu {
                setup.arg("--cpu");
            }
            self.run(&mut setup, Task::Setup)?;
            fs::remove_file(self.home.join(PENDING)).map_err(|_| "storage")?;
        } else {
            self.run(
                self.command(&python)
                    .args(["-u", "-s", "setup_moongen.py", "--check"]),
                Task::Check,
            )?;
        }
        {
            let mut v = self.view.lock().unwrap();
            if self.stopped() {
                return Err("cancelled");
            }
            v.installing = false;
            v.step = "studio";
        }
        let line = self.run(
            self.command(&python).args(["-u", "-s", "server.py"]),
            Task::Studio,
        )?;
        launch_url(&line, self.port).ok_or("startup")
    }

    fn run(&self, cmd: &mut Command, task: Task) -> Result<String> {
        let started = Instant::now();
        let failure = match task {
            Task::Python | Task::Find => "python",
            Task::Setup => "packages",
            Task::Check => "verify",
            Task::Studio => "startup",
        };
        let input = {
            let mut active = self.child.lock().unwrap();
            if self.stopped() {
                return Err("cancelled");
            }
            let (process, output) =
                Process::start(cmd, task == Task::Studio).map_err(|_| failure)?;
            *active = Some(process);
            output
        };
        let mut reason = failure;
        let mut found = String::new();
        loop {
            if self.stopped() {
                return Err("cancelled");
            }
            if matches!(task, Task::Check | Task::Studio | Task::Find)
                && started.elapsed() > Duration::from_secs(120)
            {
                return Err(failure);
            }
            match input.recv_timeout(Duration::from_millis(80)) {
                Ok((stdout, line)) => {
                    if stdout && task == Task::Studio && launch_url(&line, self.port).is_some() {
                        return Ok(line);
                    }
                    if stdout && task == Task::Find {
                        found = line;
                        continue;
                    }
                    if stdout {
                        if let Some(stage) = line.strip_prefix("MOONGEN_STAGE ") {
                            let mut v = self.view.lock().unwrap();
                            match stage {
                                "torch" => {
                                    v.step = "torch";
                                    reason = "packages";
                                }
                                "packages" => {
                                    v.step = "packages";
                                    reason = "packages";
                                }
                                "model" => {
                                    v.step = "model";
                                    reason = "model_missing";
                                }
                                "verify" => {
                                    v.step = "verify";
                                    reason = "verify";
                                }
                                "model_missing" => reason = "model_missing",
                                "cuda_missing" => reason = "cuda_missing",
                                "port_busy" => reason = "port_busy",
                                _ => (),
                            }
                        }
                        if let Some(bytes) = line
                            .strip_prefix("MOONGEN_BYTES ")
                            .and_then(|s| s.parse().ok())
                        {
                            self.view.lock().unwrap().transferred = bytes;
                        }
                    }
                    if line.contains("No space left on device")
                        || line.contains("not enough space on the disk")
                    {
                        reason = "space";
                    }
                }
                Err(RecvTimeoutError::Timeout) => continue,
                Err(RecvTimeoutError::Disconnected) => break,
            }
        }
        let mut active = self.child.lock().unwrap();
        let mut process = active.take().ok_or("cancelled")?;
        drop(active);
        // stdout and stderr have both reached EOF. Do not wait forever if a
        // helper closed its output without exiting.
        let end = Instant::now() + Duration::from_secs(5);
        while Instant::now() < end && !self.stopped() {
            if let Some(status) = process.child.try_wait().map_err(|_| failure)? {
                return if status.success() && task != Task::Studio {
                    Ok(found)
                } else {
                    Err(reason)
                };
            }
            thread::sleep(Duration::from_millis(30));
        }
        Err(reason)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::sync::atomic::AtomicUsize;

    struct Folder(PathBuf);

    impl Folder {
        fn new() -> Self {
            static NEXT: AtomicUsize = AtomicUsize::new(0);
            let id = NEXT.fetch_add(1, Ordering::Relaxed);
            let root = env::temp_dir().join(format!("moongen test {}-{id}", std::process::id()));
            fs::create_dir(&root).unwrap();
            fs::create_dir(root.join("brand")).unwrap();
            for file in STUDIO_FILES {
                fs::write(root.join(file), b"").unwrap();
            }
            Self(root)
        }
        fn home(&self) -> PathBuf {
            self.0.join("test profile")
        }
        fn launcher(&self) -> Arc<Launcher> {
            Launcher::at(self.0.clone(), self.home(), PORT)
        }

        #[cfg(unix)]
        fn script(&self, file: &str, contents: &str) {
            use std::os::unix::fs::PermissionsExt;
            let path = self.0.join(file);
            fs::create_dir_all(path.parent().unwrap()).unwrap();
            fs::write(&path, format!("#!/bin/sh\nset -eu\n{contents}\n")).unwrap();
            fs::set_permissions(path, fs::Permissions::from_mode(0o755)).unwrap();
        }
    }

    impl Drop for Folder {
        fn drop(&mut self) {
            fs::remove_dir_all(&self.0).unwrap();
        }
    }

    #[test]
    fn accept_only_the_expected_server_session() {
        let key = "0123456789abcdef0123456789abcdef";
        let good = format!("MOONGEN_URL http://127.0.0.1:{PORT}/{key}/");
        assert!(launch_url(&good, PORT).is_some());
        for invalid in [
            good.replace("127.0.0.1", "localhost"),
            good.replace(key, ""),
            good.replace(key, "../state"),
            good.replace(key, &"z".repeat(32)),
            good.clone() + "?redirect",
            good.clone() + "extra/",
            good.replace("http:", "https:"),
        ] {
            assert!(launch_url(&invalid, PORT).is_none(), "{invalid}");
        }
        assert!(launch_url(&good, PORT + 1).is_none());
    }

    #[test]
    fn preserve_browser_installations_and_do_not_start_twice() {
        let dir = Folder::new();
        assert_eq!(data_home(&dir.0, dir.home()), dir.home());
        fs::create_dir(dir.0.join("out")).unwrap();
        fs::write(dir.0.join("out/log.jsonl"), b"history").unwrap();
        assert_eq!(data_home(&dir.0, dir.home()), dir.0);
        let first = dir.launcher();
        assert_eq!(first.view.lock().unwrap().screen, "options");
        assert!(!dir.home().join("python").exists());
        let second = dir.launcher();
        assert_eq!(second.view.lock().unwrap().reason, "busy");
        assert!(second.begin(true).is_err());
        drop(first);
        assert_eq!(dir.launcher().view.lock().unwrap().screen, "options");
        assert_eq!(fs::read(dir.0.join("out/log.jsonl")).unwrap(), b"history");
    }

    #[test]
    fn interrupted_setup_remembers_the_selected_device() {
        let dir = Folder::new();
        fs::create_dir_all(dir.home().join(".venv")).unwrap();
        fs::write(dir.home().join(".venv/pyvenv.cfg"), b"").unwrap();
        for device in ["cpu", "gpu"] {
            fs::write(dir.home().join(PENDING), device).unwrap();
            let launcher = dir.launcher();
            let view = launcher.view.lock().unwrap();
            assert_eq!(view.screen, "options");
            assert_eq!(view.reason, "cancelled");
            assert_eq!(view.cpu, device == "cpu");
        }
    }

    #[cfg(unix)]
    fn wait_until(condition: impl Fn() -> bool) {
        let deadline = Instant::now() + Duration::from_secs(5);
        while !condition() {
            assert!(Instant::now() < deadline, "Timed out waiting for launcher");
            thread::sleep(Duration::from_millis(15));
        }
    }

    #[cfg(unix)]
    #[test]
    fn cancellation_reaps_the_installer_and_allows_retry() {
        let dir = Folder::new();
        dir.script(
            "runtime/uv",
            r#"echo $$ > "$MOONGEN_HOME/pid"
sleep 20"#,
        );
        let launcher = dir.launcher();
        launcher.begin(true).unwrap();
        assert!(launcher.begin(true).is_err());
        let pid = dir.home().join("pid");
        wait_until(|| pid.is_file());
        launcher.stop_setup();
        wait_until(|| launcher.view.lock().unwrap().screen == "options");
        let child: i32 = fs::read_to_string(pid).unwrap().trim().parse().unwrap();
        // SAFETY: signal zero queries the child's presence without sending a signal.
        assert_eq!(unsafe { libc::kill(child, 0) }, -1);
        dir.script("runtime/uv", "exit 1");
        launcher.begin(false).unwrap();
        wait_until(|| launcher.view.lock().unwrap().screen == "error");
        assert_eq!(launcher.view.lock().unwrap().reason, "python");
        assert_eq!(fs::read_to_string(dir.home().join(PENDING)).unwrap(), "gpu");
    }

    #[cfg(unix)]
    #[test]
    fn offline_launch_keeps_the_server_until_close() {
        let dir = Folder::new();
        dir.script(
            "test profile/.venv/bin/python",
            r#"
test "$MOONGEN_DESKTOP" = 1
test "$MOONGEN_PORT" = 8796
case "$3" in
    setup_moongen.py) test "$4" = "--check" ;;
    server.py)
        echo "MOONGEN_URL http://127.0.0.1:8796/12341234123412341234123412341234/"
        read -r line || touch "$MOONGEN_HOME/closed" ;;
    *) exit 1 ;;
esac"#,
        );
        fs::write(dir.home().join(".venv/pyvenv.cfg"), b"").unwrap();
        let launcher = dir.launcher();
        launcher.check_existing();
        wait_until(|| launcher.view.lock().unwrap().screen == "ready");
        assert!(!dir.home().join(PENDING).exists());
        assert!(launcher.begin(false).is_err());
        launcher.close();
        assert!(dir.home().join("closed").exists());
    }
}
