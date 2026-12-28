# Travel Map Reels

**Turn your travel dates and photos into a vertical film on a rotating globe.**

Created and maintained by **[Somnath Luitel](https://github.com/shreesomnath)** · [MIT license](LICENSE) · Python + FFmpeg

![Four frames from a fictional journey across the Atlantic, with an animated flight, a driving route and a photo postcard](docs/preview.jpg)

I wanted a way to see a whole year of travel in one place. A flight across the Atlantic takes a few seconds on the globe. A photo at the other end tells you why that trip mattered.

Travel Map Reels takes a dated itinerary and personal photos, draws the route over NASA satellite imagery, and exports an MP4 with a cover and caption. Run it locally or give the project to an AI assistant that can work with files and run Python. No paid map key or AI API is required by the renderer.

[Watch the 20-second demo](docs/demo.mp4) · [Try the sample](#try-the-sample) · [Use an AI assistant](#use-an-ai-assistant) · [Make your own reel](#make-your-own-reel) · [Credits](#credits-and-license)

## What it makes

| Output | Details |
| --- | --- |
| Map animation | Globe-to-region camera moves, route trails, moving vehicles, dates and estimated distance |
| Photo postcards | Full photos, gentle easing, handwritten captions and room for the map |
| Travel modes | Flight, drive, train, bus, ferry, walk and stay |
| Preview | 360 × 640 or 540 × 960 at 30 fps |
| Vertical video | 1080 × 1920 or 2160 × 3840, H.264 MP4, optional AAC audio |
| Companion files | JPEG cover, caption with map credit and a private input report |

## Use an AI assistant

**The simplest handoff** is the single-file edition [SKILL.md](downloads/SKILL.md). Download the raw file and attach it with your diary to a chat that accepts files. It includes the rendering code, a sample CSV and setup instructions. The smaller [root SKILL.md](SKILL.md) works with the surrounding project folder. A chat that cannot run code can still prepare the itinerary. Exporting an MP4 requires a Python environment with FFmpeg and enough memory and disk space.

Try this prompt after attaching the skill and your files.

> Use Travel Map Reels to make my 2026 travel diary. My dates and places are in the spreadsheet. Match the photos to the stops and tell me about any missing or ambiguous ones. Title it “Travel with Alex”. Keep the photos small enough to see the route. Use kilometers and make a silent map preview first. Once I confirm the route, give me a 1080p Reel, 4K master, cover and caption with credits.

### Install as a skill

From a downloaded copy, run `python tools/bundle.py` to create `dist/travel-map-reels.zip`. The builder includes only the six required files (`SKILL.md`, `LICENSE`, `assets/itinerary.csv`, `scripts/requirements.txt`, `scripts/reel.py` and `scripts/fetch_map.py`). It excludes your trips, downloaded map, tests and rendered videos.

Travel Map Reels is an independent project created and maintained by Somnath Luitel—it is not created by or affiliated with OpenAI, Anthropic or Google. It uses the open `SKILL.md` format so you can run it locally or use it with any AI assistant:

| Tool | Suggested path |
| --- | --- |
| [ChatGPT](https://help.openai.com/en/articles/20001066-skills-in-chatgpt) | Where Skills is available, open Plugins → Skills → Add → Upload from your computer and select the skill package. Otherwise attach the single-file edition in chat. |
| [Claude](https://support.claude.com/en/articles/12512198-how-to-create-custom-skills) | Use the skill upload option with the generated ZIP where enabled. Enable code execution for rendering. |
| [Claude Code](https://code.claude.com/docs/en/skills) | Copy the folder containing SKILL.md, scripts and assets into `~/.claude/skills/travel-map-reels/`. Invoke `/travel-map-reels`. |
| [Gemini CLI](https://geminicli.com/docs/cli/using-agent-skills/) | From the project directory, run `gemini skills link .` and check the skills list. |
| Gemini chat or another assistant | Upload the single-file edition if supported, or paste the instructions and request a completed CSV. Run the local commands below if the chat cannot export video. |

Availability varies by product, account and administrator settings. This project does not include a hosted rendering service. Review the code and your platform's data settings before sharing private files.

## Try the sample

Use Python 3.10–3.13, [FFmpeg and FFprobe](https://ffmpeg.org/download.html) with libx264, and a terminal in the project root. Keep your private working files outside this repository. Commands below use `../my-travel` as a sibling folder.

```sh
python -m venv .venv
```

Activate the environment with `source .venv/bin/activate` on macOS or Linux, or `.venv\Scripts\Activate.ps1` in Windows PowerShell. On systems where Python is named `python3`, use that name when creating the environment.

```sh
python -m pip install -r scripts/requirements.txt
python scripts/reel.py assets/itinerary.csv --check
python scripts/fetch_map.py preview ../my-travel/preview.jpg
python scripts/reel.py assets/itinerary.csv --map ../my-travel/preview.jpg --width 540 --tag "Travel with Alex" --out ../my-travel/sample
```

Open `../my-travel/sample/travel.mp4`. The example is a fictional 20.1-second route from New York to Lisbon, Porto, London and Paris. It runs without personal photos. The illustrations at the top use additional NASA astronaut photographs.

For the title and handwritten styles, install [Fraunces](https://fonts.google.com/specimen/Fraunces), [Caveat](https://fonts.google.com/specimen/Caveat), [Barlow Condensed](https://fonts.google.com/specimen/Barlow+Condensed), [DM Sans](https://fonts.google.com/specimen/DM+Sans) and [Playfair Display](https://fonts.google.com/specimen/Playfair+Display) with Fontconfig available. The renderer falls back to available fonts. Check the output for unsupported characters. For iPhone HEIC images, install the optional decoder with `python -m pip install pillow-heif`.

## Make your own reel

1. Copy [itinerary.csv](assets/itinerary.csv) to `../my-travel/trip.csv`. Open it in a spreadsheet app, replace the example rows and export as UTF-8 CSV. AI assistants can convert an existing workbook into this format.
2. Place your images in `../my-travel/photos/`. Use exact filenames. Assign each image to a leg ending at that stop. A stay row works well for extra images in the same city.
3. Use a separate row for each return or change of transport. Include visited layovers. Use approximate public coordinates where possible. Never publish your private sheet.
4. Check the input report and preview stills before rendering. Each export needs a new or empty output directory.

| Column | How to fill it in |
| --- | --- |
| date | Local date, such as `2026-07-25` |
| origin, destination | Short place names. Keep spellings consistent. |
| mode | `flight`, `drive`, `train`, `bus`, `ferry`, `walk` or `stay` |
| photos | Optional. Use a vertical bar between files, such as <code>bridge.jpg&#124;night.jpg</code>. |
| captions | Same number and order as photos, separated by vertical bars. Leave blank to use the destination. |
| via | Optional intermediate latitude and longitude pairs, such as <code>39.74 -8.81&#124;40.21 -8.43</code>. These shape the route. Give a place its own row to display its name. |
| from_lat, from_lon, to_lat, to_lon | Decimal degrees. South and west are negative. Use the same endpoints for a stay. |
| seconds | Blank for automatic pacing. Minimum 2.2 seconds and at least 1.45 seconds plus 1.25 per photo. The intro and outro add 6.6 seconds total. |

For example, these two rows would display two photos in Porto and animate the return drive.

```csv
date,origin,destination,mode,photos,captions,via,from_lat,from_lon,to_lat,to_lon,seconds
2026-04-07,Lisbon,Porto,drive,river.jpg|night.jpg,Ribeira|Porto at night,39.74 -8.81|40.21 -8.43,38.7223,-9.1393,41.1579,-8.6291,5.5
2026-04-08,Porto,Lisbon,drive,,,40.21 -8.43|39.74 -8.81,41.1579,-8.6291,38.7223,-9.1393,3.2
```

### Check, preview and export

```sh
python scripts/reel.py ../my-travel/trip.csv --photos ../my-travel/photos --check
python scripts/fetch_map.py full ../my-travel/world.jpg
python scripts/reel.py ../my-travel/trip.csv --photos ../my-travel/photos --map ../my-travel/world.jpg --width 540 --out ../my-travel/stills --stills
python scripts/reel.py ../my-travel/trip.csv --photos ../my-travel/photos --map ../my-travel/world.jpg --tag "Travel with Alex" --unit km --width 1080 --out ../my-travel/reel
python scripts/reel.py ../my-travel/trip.csv --photos ../my-travel/photos --map ../my-travel/world.jpg --tag "Travel with Alex" --unit km --width 2160 --out ../my-travel/master
```

Use `--ending "12 months · 8 countries"` for a verified personal milestone. By default the closing title counts unique endpoint labels. It does not infer countries or states from overflights. Use `--audio ../my-travel/music.wav` to add a recording you have permission to use. Short tracks are padded with silence. Without an audio file the MP4 is silent, ready for music in your editing app.

### What to check

- The distance counter sums great-circle segments through your supplied points. It cannot recover actual road mileage, flight paths or missing stops. Add waypoints for bridges, shorelines and turns. Split very long routes into legs.
- The NASA map is a historical composite, not live satellite footage or street-level imagery. The global JPEG can look soft at city scale. The 4K frame uses native graphics, user photos and a resampled map layer. Use `--credit` to supply proper attribution if you use another 2:1 equirectangular world JPEG.
- The full map download is about 26 MiB. Decoding it, compositing and encoding video can use several gigabytes of RAM. Start with the preview size on smaller machines. No GPU is required.
- The local renderer reads local files. Only the map fetcher contacts NASA. Your chat provider handles any files you upload to that provider. Keep original photos, locations, API keys and private output folders out of GitHub.

## Development

Run `python -m unittest discover -s tests -v` for the offline tests. Run `python tools/portable.py` to refresh the standalone Markdown in `dist/` after editing the skill, then copy it into `downloads/`. Run `python tools/bundle.py` for the minimal upload. The included workflow runs checks and builds the skill artifact on pushes and pull requests. It does not publish a release or process your photos.

## Credits and license

**Creator and maintainer** · [Somnath Luitel](https://github.com/shreesomnath)

Independent open-source project—not affiliated with OpenAI, Anthropic or Google.

The original software and documentation are available under the [MIT License](LICENSE). Keep the copyright and permission notice with copies or substantial portions of the software. You retain your rights to your own images. Third-party materials have their own terms.

Map imagery comes from [NASA Earth Observatory, Blue Marble Next Generation](https://science.nasa.gov/earth/earth-observatory/blue-marble-next-generation/base-topography-bathymetry/) with topography and bathymetry, July 2004. Example postcards use NASA Johnson Space Center astronaut photography of the [Iberian Peninsula](https://science.nasa.gov/earth/earth-observatory/iberian-peninsula-at-night-76777/), [London](https://science.nasa.gov/earth/earth-observatory/london-united-kingdom-5481/) and [Paris](https://science.nasa.gov/earth/earth-observatory/paris-france-8479/). No endorsement is implied. Preserve applicable image and music credits when sharing a video.
