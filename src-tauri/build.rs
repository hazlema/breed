use std::{fs, path::Path};

fn main() {
    // Only the setup UI is embedded. Never let Tauri walk the app's data directory.
    let dest = Path::new("ui/assets");
    fs::create_dir_all(dest).unwrap();
    for name in [
        "brand/mark.svg",
        "brand/wordmark.svg",
        "dm-sans.woff2",
        "docs/examples/willow-pony.png",
        "docs/examples/sea-dragon.png",
        "docs/examples/wicker-sea-dragon.png",
    ] {
        let source = Path::new("..").join(name);
        println!("cargo:rerun-if-changed={}", source.display());
        let output = dest.join(source.file_name().unwrap());
        if fs::read(&output).ok() != Some(fs::read(&source).unwrap()) {
            fs::copy(source, output).unwrap();
        }
    }
    tauri_build::build()
}
