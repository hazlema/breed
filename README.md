<h1>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="brand/logo-on-dark.svg">
    <img src="brand/logo-on-light.svg" alt="MoonGen" height="56">
  </picture>
</h1>

Give a sea dragon a wicker pony’s mane, or put a village on its back. MoonGen draws four variations at a time. Pick the features you want to keep, mix up to four images, and use any result in the next round.

**[Download MoonGen for Windows or Linux](https://github.com/hazlema/moongen/releases/latest)** · [Set up](#quick-start) · [Try the mashup](#try-the-mashup) · [Six modes](#six-ways-to-work) · [Upgrade](#upgrade-from-v010) · [Coming from Breed](#upgrade-from-breed)

| Sea dragon | Willow pony | One of the four results |
| --- | --- | --- |
| ![Teal sea dragon among mushrooms](docs/examples/sea-dragon.png) | ![Willow pony carrying a tiny village](docs/examples/willow-pony.png) | ![Wicker sea dragon with a coral fin, curled tail and village on its back](docs/examples/wicker-sea-dragon.png) |

MoonGen made all three pictures locally with [FLUX.2 Klein 4B](https://huggingface.co/black-forest-labs/FLUX.2-klein-4B). Once setup is complete, you can unplug and keep drawing. Generation needs no account, API key or credits.

## Quick start

Download the **Windows x64 ZIP** or **Linux x64 tar.xz** from the [latest release](https://github.com/hazlema/moongen/releases/latest). Extract the whole archive and keep the files together. If you already use **v0.1.0**, [keep your current library when upgrading](#upgrade-from-v010). The [browser interface](#browser-interface) is still available.

### Desktop window

1. Open **MoonGen.exe** on Windows or **MoonGen** on Linux. The first screen shows the data folder and its available space. Click the folder name to see the full path.
2. Choose **NVIDIA GPU** for CUDA or **CPU** for slower drawing on other machines. Select **Set up MoonGen** to start the downloads.
3. Leave the window open. MoonGen installs a private Python 3.12 environment and PyTorch, then checks for FLUX.2 Klein in your Hugging Face cache. A new model download is about 16 GB, plus space for Python, packages and artwork. You can stop setup and resume later.
4. Studio opens in the same window. When the light beside **FLUX.2 Klein** turns green, enter a concept and click **Start fresh**. Later launches check the installation offline and go straight to Studio.

![MoonGen first run with device selection and an interactive example mashup](docs/screenshots/setup.png)

The desktop window uses WebKitGTK 4.1 and GTK 3 on Linux, or the [Microsoft Edge WebView2 Runtime](https://developer.microsoft.com/microsoft-edge/webview2/) on Windows. The included [uv](https://github.com/astral-sh/uv) installer leaves your system Python and PATH alone. Close MoonGen when a round is finished to stop its local server. PNG and ZIP exports go to Downloads.

**Your files** live in `~/.local/share/studio.moongen.desktop` on Linux or `%LOCALAPPDATA%\studio.moongen.desktop` on Windows by default. The desktop window reuses an existing MoonGen environment or library next to the executable when upgrading in place. Back up `out/` and `gallery/` together. Model weights stay in the shared Hugging Face cache.

- To change devices or repair the installation, close MoonGen and run `./MoonGen --setup` on Linux or `.\MoonGen.exe --setup` in PowerShell. Setup waits for your confirmation.
- For a custom data folder, set `MOONGEN_HOME` to an absolute path before starting MoonGen. You can also use this setting to point the browser launcher at a desktop installation. Close the other window or server before opening the same library.
- The desktop server uses a private path on `127.0.0.1:8796`. Set `MOONGEN_DESKTOP_PORT` to another unused port if necessary. The browser interface below uses its own address.

### Browser interface

The original browser launchers are included. For manual setup, open a terminal in the extracted, writable `MoonGen` folder.

- Install **64-bit Python 3.12** with `venv` and `pip`. The downloads contain the app, launchers and examples. Setup installs the Python packages in `.venv` and downloads about 16 GB of model files into your Hugging Face cache. Allow extra space for packages and artwork.
- The default setup uses **NVIDIA CUDA**. We tested it on a 16 GB GeForce RTX 4080 SUPER. For another GPU or a machine without one, append `--cpu` to the setup command. This slower mode is remembered for future launches.

#### Windows PowerShell

```powershell
py -3.12 setup_moongen.py
.\run.ps1
```

If PowerShell blocks scripts, start the server with `.\.venv\Scripts\python.exe server.py` instead. If your Python 3.12 installation uses `python`, use it in place of `py -3.12`.

#### Linux

```bash
python3.12 setup_moongen.py
./run.sh
```

Open **[127.0.0.1:8795](http://127.0.0.1:8795)** in your browser. When the green dot appears beside **FLUX.2 Klein**, enter a concept and click **Start fresh**. Keep the terminal open while you work. Press **Ctrl+C** there to stop the server.

<details>
<summary><strong>Setup checks and troubleshooting</strong></summary>

- If a download stops, repeat the setup command with the same options. Run `setup_moongen.py --check` with Python 3.12 to check the installation offline.
- To use the CPU for a single launch of a CUDA install, run `.\run.ps1 -Cpu` or `MOONGEN_CPU=1 ./run.sh`. For a different CUDA build, see the [PyTorch installation instructions](https://pytorch.org/get-started/locally/).
- Use `.\run.ps1 -Check` or `./run.sh --check` to check for another server. Relaunching replaces a server started by the launcher from this folder. Stop it first if a round is running.
- The server listens on the loopback interface. Set `MOONGEN_PORT` before launch to use another port. Previous `BREED_` environment variables still work.
- To check a download, save its `.sha256` file alongside the archive. On Linux run `sha256sum --check <checksum-file>`. On Windows compare the output of `Get-FileHash <archive> -Algorithm SHA256` with the hash in the checksum file.

</details>

## Upgrade from v0.1.0

1. Finish any active round, stop the old server and back up `out/` and `gallery/` together.
2. Extract the new archive separately. Copy the **contents** of its `MoonGen` folder into your existing MoonGen folder, replacing the app files. Leave `.venv/`, `out/` and `gallery/` in place. The new executable should sit beside `server.py`.
3. Open **MoonGen** or **MoonGen.exe**. MoonGen checks the existing environment and model cache offline. If anything is missing, the window guides you through setup.

If you prefer to keep the two app folders separate, set `MOONGEN_HOME` to the absolute path of the old MoonGen folder before launching the new executable. Use only one copy at a time.

## Upgrade from Breed

MoonGen is the new name for Breed. The former **Breed** mode is now **Mix**. The history format, recipes, gallery and browser port are unchanged.

1. Stop the old server. Back up both `out/` and `gallery/`. They hold your images, settings, references and recipes.
2. If you extracted a new copy, copy those two folders into it **before the first launch**. Keep the backup and avoid overwriting an existing library. If you pulled the rename into your current checkout, leave the folders where they are.
3. Open MoonGen or run browser setup in the new folder. Model files already present in your user cache can be reused. Check the history limit in Settings before generating new rounds.

## Try the mashup

1. Choose **Mix** and the **Storybook** style. Enter `a miniature horse woven from honey-colored willow, a flowing wicker mane and tiny leather bridle` in **Concept**. Turn on **Plain background** and click **Start fresh**.
2. Leave the results unpicked. Turn off **Plain background**. Set **Concept** to `a tiny sea dragon`, choose **Subject**, and enter `teal scales and bright coral fins` in **Steer**. Click **Start fresh** again.
3. Pick one dragon and one pony. Change **Concept** to `a wicker sea dragon` and **Steer** to `a tiny village on its back`. Click **Mix 2**.

![Studio with the sea dragon and willow pony selected from different rounds](docs/screenshots/studio.png)

Every round takes four different directions. Click **Again** for a fresh roll of the recipe, or pick one result to vary it.

<details>
<summary><strong>See the result up close and keep a favorite detail</strong></summary>

Open **View** to see the parents, prompt, and seed. Choose **Lock a part** and draw a box around a detail like the village. The crop guides the next drawing, so the detail can still change.

![Image viewer showing the hybrid, its two parents and the controls for locking details and exporting](docs/screenshots/mashup.png)

</details>

## Six ways to work

| Mode | What to try |
| --- | --- |
| **Mix** | Start fresh, vary one image, or mix up to four picks from History or Gallery. |
| **Restyle** | Keep the first pick’s subject and borrow the colors, texture, or line work of another. |
| **Style sweep** | Try four styles at once. Choose one of 20 presets to include in the set. |
| **Turnaround** | Explore front, three-quarter, side, and back views. |
| **Poses** | Get a neutral pose for rigging and three more full-body poses. |
| **Expressions** | Try four close-ups with different emotions. |

![Style sweep showing the same creature in chibi, watercolour, cut paper and neon styles above the original mashups](docs/screenshots/style-sweep.png)

**Bring your own photos.** Drop, paste, or upload a picture. Pin up to two references for the whole round. **Look** borrows color, light, and texture. **Subject** brings the object itself into the picture. Both work offline.

## Optional image search

Online search is **off by default**. When enabled with **Use photos**, MoonGen sends **Steer** text to photo providers as you type and downloads matching photos. Your own images stay local.

1. Click **Search off** beside **Steer**, or open **Settings** with the gear.
2. Turn on **Online image search**. To try Pexafy first, [get a free key](https://pexafy.com/dashboard/api-keys/create/) and paste it into **Pexafy API key**. Openverse and Wikimedia Commons work without a key.
3. Click **Save settings**. With **Use photos** on, type at least three characters in **Steer** and pick a reference.

<details>
<summary><strong>See Settings and manage your key</strong></summary>

![Online image search switch, optional Pexafy key field and history limit](docs/screenshots/settings.png)

Paste a replacement key or click **Remove**, then **Save settings**. Turning search off keeps the key for later. See [Pexafy’s quickstart](https://docs.pexafy.com/quickstart) for account setup.

MoonGen stores new keys at `~/.config/moongen/pexafy.key` on Linux or `%USERPROFILE%\.config\moongen\pexafy.key` on Windows. `XDG_CONFIG_HOME` overrides the configuration folder. MoonGen also recognizes an existing key in the data folder or the old `breed` profile. If you moved to a fresh install, you can paste the key again in Settings. Keep keys out of shared files.

</details>

## Gallery and exports

Click the star to save an image to Gallery. Click it again to unstar without leaving your current view. In the image viewer, **S** does the same thing.

History keeps the latest **100 images** by default. Change the limit in **Settings**. Older unsaved images are deleted as history fills up. Starred images stay in Gallery. If an image has already left History, MoonGen asks before deleting its last copy.

![Gallery with eight named favorites, tag filters and a ZIP download](docs/screenshots/gallery.png)

- Name favorites, filter by tag, and download a PNG or a ZIP of the filtered collection.
- **Make it 2× bigger** renders a larger version. **Cut out background** creates a transparent PNG and works best on plain backgrounds.
- Bring a PNG into [MoonCut](https://github.com/hazlema/mooncut) as artwork. If you turn it into an SVG, you can edit the parts in [MoonDraw](https://github.com/hazlema/moondraw) before rigging them in MoonCut.

MoonGen creates `out/` and `gallery/` on first launch. Back up both to keep your history, references, recipes, and favorites. Git ignores these folders, `backup/`, and `*.key` files. Leave them out of any ZIP you share, too.

Press **1–4** to pick from the newest round, **Enter** to generate, and **?** for all shortcuts.

## About and updates

Click the MoonGen logo or choose **Settings → About MoonGen** for the version, MoonTools links and credits. Click the sky to make the cow jump back.

Choose **Settings → Check for updates** for a manual check. Daily checks are off by default. If enabled, the first launch each day requests a small version file from GitHub. GitHub receives your IP address and counts downloads. MoonGen sends no images, prompts, keys or device ID. Before installing an update, [back up your library](#upgrade-from-v010).

## Development

Use Python 3.12 and stable Rust. On Linux install the GTK 3 and WebKitGTK 4.1 development packages. The [release workflow](.github/workflows/release.yml) lists the build dependencies for each runner.

- Run `python tools/release.py --desktop linux-x64` on Linux or `python tools/release.py --desktop windows-x64` on Windows. Linux can also cross-compile with the Rust `x86_64-pc-windows-gnu` target and MinGW on PATH.
- Builds use the locked Rust dependencies and verify the pinned uv wheel before extracting it. The packager checks the server, Cargo and Tauri versions, then verifies each file and checksum in `dist/releases/`. Pass `--verify` with the same target to check a build again. Running without `--desktop` creates both browser-only archives.
- Run `python -m unittest discover -s tests -v` with NumPy and Pillow. Set `MOONGEN_TEST_WINDOW=1` after building to open the extracted desktop application in a temporary profile. On Linux use `xvfb-run -a` and install `xdotool` for this check. Tests need no GPU or model download.
- The release workflow builds the two applications separately and prepares a draft on a matching version tag. `python tools/usage.py` reads public GitHub download counts.
