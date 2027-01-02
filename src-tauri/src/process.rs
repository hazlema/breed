//! Each operation owns one process tree. Never find, replace or kill another
//! copy by process name or port. This also covers pip and its subprocesses.
use std::{
    io::{self, BufRead, BufReader, Read},
    process::{Child, Command, Stdio},
    sync::mpsc::{self, Receiver, Sender},
    thread,
    time::{Duration, Instant},
};

pub struct Process {
    pub child: Child,
    studio: bool,
    #[cfg(windows)]
    _job: job::Job,
}

fn drain(input: impl Read + Send + 'static, tx: Sender<(bool, String)>, stdout: bool) {
    thread::spawn(move || {
        for line in BufReader::new(input).split(b'\n').map_while(Result::ok) {
            if line.len() < 4096 {
                // Continue draining after the Studio handshake so a later log
                // write cannot block or break the running Python worker.
                let _ = tx.send((stdout, String::from_utf8_lossy(&line).trim().to_owned()));
            }
        }
    });
}

impl Process {
    pub fn start(
        command: &mut Command,
        studio: bool,
    ) -> io::Result<(Self, Receiver<(bool, String)>)> {
        command
            .stdin(if studio {
                Stdio::piped()
            } else {
                Stdio::null()
            })
            .stdout(Stdio::piped())
            .stderr(Stdio::piped());
        #[cfg(unix)]
        {
            use std::os::unix::process::CommandExt;
            command.process_group(0);
        }
        #[cfg(windows)]
        {
            use std::os::windows::process::CommandExt;
            command.creation_flags(0x08000000); // CREATE_NO_WINDOW
        }
        let mut child = command.spawn()?;
        #[cfg(windows)]
        let job = match job::Job::attach(&child) {
            Ok(job) => job,
            Err(error) => {
                let _ = child.kill();
                let _ = child.wait();
                return Err(error);
            }
        };
        let (tx, rx) = mpsc::channel();
        drain(child.stdout.take().unwrap(), tx.clone(), true);
        drain(child.stderr.take().unwrap(), tx, false);
        Ok((
            Self {
                child,
                studio,
                #[cfg(windows)]
                _job: job,
            },
            rx,
        ))
    }
}

impl Drop for Process {
    fn drop(&mut self) {
        // A reaped PID can already belong to another process.
        if matches!(self.child.try_wait(), Ok(Some(_))) {
            return;
        }
        if self.studio {
            drop(self.child.stdin.take());
            let until = Instant::now() + Duration::from_secs(4);
            while Instant::now() < until {
                if matches!(self.child.try_wait(), Ok(Some(_))) {
                    return;
                }
                thread::sleep(Duration::from_millis(30));
            }
        }
        #[cfg(unix)]
        {
            // SAFETY: start() created this child's own process group.
            unsafe {
                libc::kill(-(self.child.id() as i32), libc::SIGKILL);
            }
        }
        let _ = self.child.kill();
        let _ = self.child.wait();
        // Dropping the Windows job closes every remaining descendant.
    }
}

#[cfg(windows)]
mod job {
    use std::{
        io,
        os::windows::io::{AsRawHandle, FromRawHandle, OwnedHandle},
        process::Child,
    };
    use windows_sys::Win32::System::JobObjects::*;

    pub struct Job {
        _handle: OwnedHandle,
    }

    impl Job {
        pub fn attach(child: &Child) -> io::Result<Self> {
            // SAFETY: own the job handle exactly once. The child handle is
            // borrowed until AssignProcessToJobObject returns.
            unsafe {
                let raw = CreateJobObjectW(std::ptr::null(), std::ptr::null());
                if raw.is_null() {
                    return Err(io::Error::last_os_error());
                }
                let job = Self {
                    _handle: OwnedHandle::from_raw_handle(raw),
                };
                let mut limits: JOBOBJECT_EXTENDED_LIMIT_INFORMATION = std::mem::zeroed();
                limits.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;
                if SetInformationJobObject(
                    raw,
                    JobObjectExtendedLimitInformation,
                    (&limits as *const JOBOBJECT_EXTENDED_LIMIT_INFORMATION).cast(),
                    std::mem::size_of_val(&limits) as u32,
                ) == 0
                    || AssignProcessToJobObject(raw, child.as_raw_handle()) == 0
                {
                    return Err(io::Error::last_os_error());
                }
                Ok(job)
            }
        }
    }
}
