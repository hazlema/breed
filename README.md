# Breed

**The ultimate image mashup tool.** Start with a few words. Breed draws four ideas. Pick your favorites, mix them together, and use the best result as a parent in the next round.

**Image generation runs 100% locally** with [FLUX.2 Klein 4B](https://huggingface.co/black-forest-labs/FLUX.2-klein-4B). After the one-time setup, you can unplug and keep creating. No account, API key, or generation credits needed.

| First pick · Sea dragon | Second pick · Willow pony | One of four offspring |
| --- | --- | --- |
| ![Teal sea dragon among mushrooms](docs/examples/sea-dragon.png) | ![Willow pony carrying a tiny village](docs/examples/willow-pony.png) | ![Wicker sea dragon with a coral fin, curled tail and village on its back](docs/examples/wicker-sea-dragon.png) |

The pony kept its village. The dragon supplied the fin and tail. Breed made all three images offline.

[Quick start](#quick-start) · [Try the mashup](#try-the-mashup) · [Image search](#optional-image-search) · [Gallery and exports](#gallery-and-exports)

## Quick start

Breed includes [run.ps1](run.ps1) for Windows PowerShell and [run.sh](run.sh) for Linux. Use Python 3.12. Breed defaults to NVIDIA CUDA. The [model card](https://huggingface.co/black-forest-labs/FLUX.2-klein-4B) suggests about 13 GB of VRAM. CPU mode works too and takes longer.

<details>
<summary><strong>First run · Windows PowerShell</strong></summary>

Extract Breed and open PowerShell in the folder containing `run.ps1`. These commands use the virtual environment directly, so you can skip activation. Allow about 16 GB for the model plus space for Python packages and artwork.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\hf.exe download black-forest-labs/FLUX.2-klein-4B `
  --include 'model_index.json' --include 'scheduler/*' `
  --include 'text_encoder/*' --include 'tokenizer/*' `
  --include 'transformer/*' --include 'vae/*'
```

If your Python 3.12 installation uses `python` instead of `py`, use `python -m venv .venv` for the first command.

</details>

<details>
<summary><strong>First run · Linux Bash</strong></summary>

From the Breed folder, create a virtual environment. Allow about 16 GB for model weights, plus space for Python packages and artwork.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Download the components into your Hugging Face cache using the same account you'll run Breed under.

```bash
hf download black-forest-labs/FLUX.2-klein-4B \
  --include 'model_index.json' --include 'scheduler/*' \
  --include 'text_encoder/*' --include 'tokenizer/*' \
  --include 'transformer/*' --include 'vae/*'
```

</details>

After setup, run the command for your terminal from the Breed folder.

| Terminal | Launch with GPU | Launch with CPU | Check for a running copy |
| --- | --- | --- | --- |
| Windows PowerShell | `.\run.ps1` | `.\run.ps1 -Cpu` | `.\run.ps1 -Check` |
| Linux Bash | `./run.sh` | `BREED_CPU=1 ./run.sh` | `./run.sh --check` |

Open [http://127.0.0.1:8795](http://127.0.0.1:8795) and wait for the green dot next to **FLUX.2 Klein**. Press **Ctrl+C** in the terminal to stop. Launching again replaces the server from this folder. The check command only reports its status.

If PowerShell blocks scripts, you can start Breed directly with `.\.venv\Scripts\python.exe .\server.py`. Stop that copy with **Ctrl+C** before launching another one.

Breed loads cached weights at startup. If the download is interrupted, rerun the download command. If your GPU needs a specific CUDA build, follow the [PyTorch installation instructions](https://pytorch.org/get-started/locally/) in the same environment.

## Try the mashup

1. Choose **Breed** and the **Storybook** style. Enter `a miniature horse woven from honey-colored willow, a flowing wicker mane and tiny leather bridle` in **Concept**. Turn on **Plain background** and click **Start fresh**.
2. Leave the results unpicked. Turn off **Plain background**. Set **Concept** to `a tiny sea dragon`, choose **Subject**, and enter `teal scales and bright coral fins` in **Steer**. Click **Start fresh** again.
3. Pick one dragon and one pony. Change **Concept** to `a wicker sea dragon` and **Steer** to `a tiny village on its back`. Click **Breed 2**.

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
| **Breed** | Start fresh, vary one image, or mix up to four picks from History or Gallery. |
| **Restyle** | Keep the first pick’s subject and borrow the colors, texture, or line work of another. |
| **Style sweep** | Try four styles at once. Choose one of 20 presets to include in the set. |
| **Turnaround** | Explore front, three-quarter, side, and back views. |
| **Poses** | Get a neutral pose for rigging and three more full-body poses. |
| **Expressions** | Try four close-ups with different emotions. |

![Style sweep showing the same creature in stained glass, flat vector, line art and sticker styles above the original mashups](docs/screenshots/style-sweep.png)

**Bring your own photos.** Drop, paste, or upload a picture. Pin up to two references for the whole round. **Look** borrows color, light, and texture. **Subject** brings the object itself into the picture. Both work offline.

## Optional image search

Online search is **off by default**. When enabled with **Use photos**, Breed sends **Steer** text to photo providers as you type and downloads matching photos. Your own images stay local.

1. Click **Search off** beside **Steer**, or open **Settings** with the gear.
2. Turn on **Online image search**. To try Pexafy first, [get a free key](https://pexafy.com/dashboard/api-keys/create/) and paste it into **Pexafy API key**. Openverse and Wikimedia Commons work without a key.
3. Click **Save settings**. With **Use photos** on, type at least three characters in **Steer** and pick a reference.

<details>
<summary><strong>See Settings and manage your key</strong></summary>

![Online image search switch, optional Pexafy key field and history limit](docs/screenshots/settings.png)

Paste a replacement key or click **Remove**, then **Save settings**. Turning search off keeps the key for later. See [Pexafy’s quickstart](https://docs.pexafy.com/quickstart) for account setup.

Breed stores new keys in your user profile at `~\.config\breed\pexafy.key` on Windows or `~/.config/breed/pexafy.key` on Linux. If set, `XDG_CONFIG_HOME` overrides the configuration folder. Existing installations with `pexafy.key` in the Breed folder keep using that file.

</details>

## Gallery and exports

Click the star to save an image to Gallery. Click it again to unstar without leaving your current view. In the image viewer, **S** does the same thing.

History keeps the latest **100 images** by default. Change the limit in **Settings**. Older unsaved images are deleted as history fills up. Starred images stay in Gallery. If an image has already left History, Breed asks before deleting its last copy.

![Gallery with eight named favorites, tag filters and a ZIP download](docs/screenshots/gallery.png)

- Name favorites, filter by tag, and download a PNG or a ZIP of the filtered collection.
- **Make it 2× bigger** renders a larger version. **Cut out background** creates a transparent PNG and works best on plain backgrounds.
- For animation, take a favorite PNG into Mooncut for SVG conversion and rigging.

Breed creates `out/` and `gallery/` on first launch. Back up both to keep your history, references, recipes, and favorites. Git ignores these folders, `backup/`, and `*.key` files. Leave them out of any ZIP you share, too.

Press **1–4** to pick from the newest round, **Enter** to generate, and **?** for all shortcuts.
