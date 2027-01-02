#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

mod launcher;
mod process;

use launcher::{Launcher, View};
use std::{
    fs,
    path::{Path, PathBuf},
    sync::Arc,
};
use tauri::{
    webview::{Color, DownloadEvent, NewWindowResponse},
    Manager, RunEvent, State, Url, WebviewUrl, WebviewWindow, WebviewWindowBuilder,
};

fn setup_origin(url: &Url) -> bool {
    matches!(
        (url.scheme(), url.host_str()),
        ("tauri", Some("localhost")) | ("http" | "https", Some("tauri.localhost"))
    ) && url.port().is_none()
        && matches!(url.path(), "" | "/" | "/index.html")
}

fn require_setup(window: &WebviewWindow) -> Result<(), &'static str> {
    if window.label() == "main" && window.url().is_ok_and(|url| setup_origin(&url)) {
        Ok(())
    } else {
        Err("Setup is only available in the launcher.")
    }
}

#[tauri::command]
async fn setup_status(
    window: WebviewWindow,
    launcher: State<'_, Arc<Launcher>>,
) -> Result<View, &'static str> {
    require_setup(&window)?;
    Ok(launcher.view.lock().unwrap().clone())
}

#[tauri::command]
async fn install(
    window: WebviewWindow,
    launcher: State<'_, Arc<Launcher>>,
    cpu: bool,
) -> Result<(), &'static str> {
    require_setup(&window)?;
    launcher.begin(cpu)
}

#[tauri::command]
async fn cancel(
    window: WebviewWindow,
    launcher: State<'_, Arc<Launcher>>,
) -> Result<(), &'static str> {
    require_setup(&window)?;
    launcher.stop_setup();
    Ok(())
}

fn download_kind(studio: &Url, url: &Url) -> Option<&'static str> {
    if url.origin() != studio.origin() {
        return None;
    }
    let path = url.path().strip_prefix(studio.path())?;
    if path == "gallery.zip" && url.query()?.starts_with("ids=") {
        return Some("zip");
    }
    let id = path
        .strip_prefix("img/")
        .or_else(|| path.strip_prefix("cutout/"))?
        .strip_suffix(".png")?;
    (url.query() == Some("dl=1") && id.len() == 12 && id.bytes().all(|c| c.is_ascii_hexdigit()))
        .then_some("png")
}

fn download_path(folder: &Path, suggested: &Path, kind: &str) -> Option<PathBuf> {
    // WebKit and WebView2 can add " (1)" to the suggested name before this callback.
    let raw = suggested.file_stem()?.to_str()?;
    let stem = raw
        .strip_suffix(')')
        .and_then(|s| s.rsplit_once(" ("))
        .filter(|(_, n)| !n.is_empty() && n.bytes().all(|b| b.is_ascii_digit()))
        .map_or(raw, |(base, _)| base);
    if stem.is_empty()
        || suggested.extension()?.to_str()? != kind
        || !stem
            .chars()
            .all(|c| c.is_alphanumeric() || matches!(c, '-' | '_'))
    {
        return None;
    }
    fs::create_dir_all(folder).ok()?;
    let mut dest = folder.join(format!("{stem}.{kind}"));
    for n in 1..=10_000 {
        match dest.symlink_metadata() {
            Err(err) if err.kind() == std::io::ErrorKind::NotFound => return Some(dest),
            Err(_) => return None,
            Ok(_) => dest = folder.join(format!("{stem} ({n}).{kind}")),
        }
    }
    None
}

fn download_notice(view: &tauri::Webview, success: bool) {
    let event = format!("new CustomEvent('moongen-download',{{detail:{success}}})");
    let _ = view.eval(format!("window.dispatchEvent({event})"));
}

fn setup(app: &mut tauri::App) -> Result<(), Box<dyn std::error::Error>> {
    let root = std::env::current_exe()?
        .parent()
        .ok_or("Cannot locate MoonGen")?
        .to_owned();
    let launcher = Launcher::new(root, app.path().app_local_data_dir()?);
    let downloads = app
        .path()
        .download_dir()
        .or_else(|_| app.path().home_dir().map(|p| p.join("Downloads")))?;
    app.manage(launcher.clone());
    let navigation = launcher.clone();
    let saving = launcher.clone();
    WebviewWindowBuilder::new(app, "main", WebviewUrl::App("index.html".into()))
        .title("MoonGen")
        .inner_size(1180., 780.)
        .min_inner_size(780., 540.)
        .prevent_overflow()
        .center()
        .background_color(Color(17, 18, 21, 255))
        .disable_drag_drop_handler()
        .on_navigation(move |target| {
            if setup_origin(target) {
                return true;
            }
            navigation
                .view
                .lock()
                .unwrap()
                .studio
                .as_ref()
                .is_some_and(|studio| target == studio || download_kind(studio, target).is_some())
        })
        .on_new_window(|_, _| NewWindowResponse::Deny)
        .on_document_title_changed(|window, title| {
            if matches!(title.as_str(), "MoonGen Setup" | "MoonGen") {
                let _ = window.set_title(&title);
            }
        })
        .on_download(move |view, event| {
            match event {
                DownloadEvent::Requested { url, destination } => {
                    let kind = saving
                        .view
                        .lock()
                        .unwrap()
                        .studio
                        .as_ref()
                        .and_then(|studio| download_kind(studio, &url));
                    let Some(path) =
                        kind.and_then(|kind| download_path(&downloads, destination, kind))
                    else {
                        download_notice(&view, false);
                        return false;
                    };
                    *destination = path;
                }
                DownloadEvent::Finished { success, .. } => {
                    download_notice(&view, success);
                }
                _ => {}
            }
            true
        })
        .build()?;
    launcher.check_existing();
    Ok(())
}

fn main() {
    #[cfg(windows)]
    if tauri::webview_version().is_err() {
        use windows_sys::{
            w,
            Win32::UI::WindowsAndMessaging::{MessageBoxW, MB_ICONERROR, MB_OK},
        };
        // SAFETY: both UTF-16 messages are static and no window exists yet.
        unsafe {
            MessageBoxW(std::ptr::null_mut(),
                w!("MoonGen needs the Microsoft Edge WebView2 Runtime.\n\nInstall or repair the Evergreen Runtime at\nhttps://developer.microsoft.com/microsoft-edge/webview2/\nthen reopen MoonGen."),
                w!("MoonGen"),MB_ICONERROR | MB_OK);
        }
        std::process::exit(1);
    }
    let app = tauri::Builder::default()
        .invoke_handler(tauri::generate_handler![setup_status, install, cancel])
        .setup(setup)
        .build(tauri::generate_context!())
        .expect("Unable to start MoonGen");
    app.run(|handle, event| {
        if let RunEvent::Exit = event {
            if let Some(launcher) = handle.try_state::<Arc<Launcher>>() {
                launcher.close();
            }
        }
    });
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn only_the_embedded_setup_can_install() {
        for link in [
            "tauri://localhost",
            "tauri://localhost/",
            "http://tauri.localhost/index.html",
        ] {
            assert!(setup_origin(&link.parse().unwrap()));
        }
        for link in [
            "http://127.0.0.1:8796/",
            "http://tauri.localhost:8080/",
            "https://example.com/",
        ] {
            assert!(!setup_origin(&link.parse().unwrap()));
        }
    }

    #[test]
    fn only_studio_downloads_are_accepted() {
        let studio: Url = "http://127.0.0.1:8796/secret/".parse().unwrap();
        for path in [
            "img/14116ba24463.png?dl=1",
            "cutout/14116ba24463.png?dl=1",
            "gallery.zip?ids=14116ba24463",
        ] {
            assert!(download_kind(&studio, &studio.join(path).unwrap()).is_some());
        }
        for path in [
            "img/cmd.exe?dl=1",
            "/img/14116ba24463.png?dl=1",
            "../other/gallery.zip?ids=1",
            "https://example.org/secret/gallery.zip?ids=1",
            "/secret/state",
        ] {
            assert!(download_kind(&studio, &studio.join(path).unwrap()).is_none());
        }
    }

    #[test]
    fn save_under_downloads_without_overwriting() {
        let folder = std::env::temp_dir().join(format!("moongen-save-{}", std::process::id()));
        fs::create_dir(&folder).unwrap();
        let name = Path::new("../test/butterfly-d1a7c5.png");
        let file = download_path(&folder, name, "png").unwrap();
        assert_eq!(file, folder.join("butterfly-d1a7c5.png"));
        fs::write(file, b"exists").unwrap();
        assert_eq!(
            download_path(&folder, name, "png").unwrap(),
            folder.join("butterfly-d1a7c5 (1).png")
        );
        let numbered = Path::new("butterfly-d1a7c5 (1).png");
        let second = download_path(&folder, numbered, "png").unwrap();
        assert_eq!(second, folder.join(numbered));
        fs::write(second, b"second").unwrap();
        assert_eq!(
            download_path(&folder, numbered, "png").unwrap(),
            folder.join("butterfly-d1a7c5 (2).png")
        );
        assert!(download_path(&folder, Path::new("test.exe"), "png").is_none());
        assert!(download_path(&folder, Path::new("not a file (word).png"), "png").is_none());
        fs::remove_dir_all(folder).unwrap();
    }
}
