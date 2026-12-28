# Travel Map Reels

**Turn your travel dates and photos into a vertical film on a rotating globe.**

Created and maintained by **[Somnath Luitel](https://github.com/shreesomnath)** · [MIT license](LICENSE) · Python + FFmpeg

![Four frames from a fictional journey across the Atlantic, with an animated flight, a driving route and a photo postcard](docs/preview.jpg)

I wanted a way to see a whole year of travel in one place. A flight across the Atlantic takes a few seconds on the globe. A photo at the other end tells you why that trip mattered.

Travel Map Reels takes a dated itinerary and personal photos, draws the route over NASA satellite imagery, and exports an MP4 with a cover and caption. Run it locally or give the project to an AI assistant that can work with files and run Python. No paid map key or AI API is required by the renderer.

[Watch the 20-second demo](docs/demo.mp4) · [Quick start](#quick-start) · [Use an AI assistant](#use-an-ai-assistant) · [Make your own reel](#make-your-own-reel) · [Credits](#credits-and-license)

## What it makes

| Output | Details |
| --- | --- |
| Map animation | Globe-to-region camera moves, route trails, moving vehicles, dates and estimated distance |
| Photo postcards | Full photos, gentle easing, handwritten captions and room for the map |
| Travel modes | Flight, drive, train, bus, ferry, walk and stay |
| Preview | 540 × 960 at 30 fps, or one still per stop |
| Video | 1080 × 1920 or 2160 × 3840 vertical, plus 4:5, 1:1 and 16:9; 30 or 60 fps; H.264 MP4, optional AAC audio |
| Look | Glowing anti-aliased routes, graded NASA imagery, Fraunces, Caveat and Playfair typography, four color themes |
| Companion files | JPEG cover, caption with map credit and a private input report |

## Use an AI assistant

**The simplest handoff** is the single-file edition [SKILL.md](downloads/SKILL.md). Download the raw file and attach it with your diary to a chat that accepts files. It includes the rendering code, a sample CSV and setup instructions. The smaller [root SKILL.md](SKILL.md) works with the surrounding project folder. A chat that cannot run code can still prepare the itinerary. Exporting an MP4 requires a Python environment with FFmpeg and enough memory and disk space.

Try this prompt after attaching the skill and your files.

> Use Travel Map Reels to make my 2026 travel diary. My dates and places are in the spreadsheet. Match the photos to the stops and tell me about any missing or ambiguous ones. Title it “Travel with Alex”. Keep the photos small enough to see the route. Use kilometers and make a silent map preview first. Once I confirm the route, give me a 1080p Reel, 4K master, cover and caption with credits.

### Install as a skill

From a downloaded copy, run `python tools/bundle.py` to create `dist/travel-map-reels.zip`. The builder includes only the required files (`SKILL.md`, `LICENSE`, the two sample sheets, `scripts/requirements.txt` and the four scripts in `scripts/`). It excludes your trips, downloaded map, tests and rendered videos.

Travel Map Reels is an independent project created and maintained by Somnath Luitel—it is not created by or affiliated with OpenAI, Anthropic or Google. It uses the open `SKILL.md` format so you can run it locally or use it with any AI assistant:

| Tool | Suggested path |
| --- | --- |
| [ChatGPT](https://help.openai.com/en/articles/20001066-skills-in-chatgpt) | Where Skills is available, open Plugins → Skills → Add → Upload from your computer and select the skill package. Otherwise attach the single-file edition in chat. |
| [Claude](https://support.claude.com/en/articles/12512198-how-to-create-custom-skills) | Use the skill upload option with the generated ZIP where enabled. Enable code execution for rendering. |
| [Claude Code](https://code.claude.com/docs/en/skills) | Copy the folder containing SKILL.md, scripts and assets into `~/.claude/skills/travel-map-reels/`. Invoke `/travel-map-reels`. |
| [Gemini CLI](https://geminicli.com/docs/cli/using-agent-skills/) | From the project directory, run `gemini skills link .` and check the skills list. |
| Gemini chat or another assistant | Upload the single-file edition if supported, or paste the instructions and request a completed CSV. Run the local commands below if the chat cannot export video. |

Availability varies by product, account and administrator settings. This project does not include a hosted rendering service. Review the code and your platform's data settings before sharing private files.

## Quick start

Use Python 3.10 or newer and [FFmpeg](https://ffmpeg.org/download.html) (`brew install ffmpeg` on macOS, `winget install ffmpeg` on Windows, `sudo apt install ffmpeg` on Debian or Ubuntu).

```sh
python -m venv .venv
source .venv/bin/activate          # Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r scripts/requirements.txt
python scripts/reel.py make assets/itinerary-simple.csv --quality preview
```

The first `make` downloads the NASA map and the open-licensed fonts once, verifies them by checksum and keeps them in your user cache. It then checks the sheet, renders and writes a new `itinerary-simple-reel/` folder beside the CSV with `travel.mp4`, `cover.jpg`, `caption.txt`, `check.json` and the fully resolved `route.csv`. Earlier renders are never overwritten. Optionally run `python -m pip install .` to get a `travel-reel` command that works from any folder.

## Make your own reel

1. Make a private folder outside this repository, such as `~/my-travel`, and put your sheet there as `trip.csv`.
2. Write one row per leg in travel order. Only four columns are required:

   ```csv
   date,origin,destination,mode
   2026-07-25,Kathmandu,Pokhara,drive
   2026-07-28,Pokhara,Pokhara,stay
   2026-07-30,Pokhara,Doha,flight
   ```

3. Put your photos in `~/my-travel/photos/`.
4. Render:

```sh
python scripts/reel.py make ~/my-travel/trip.csv --auto-photos --tag "Travel with Alex" --unit km --quality preview
python scripts/reel.py make ~/my-travel/trip.csv --auto-photos --tag "Travel with Alex" --unit km
```

Check the preview, then render again without `--quality preview` for the 1080 × 1920 Reel, or with `--quality 4k` for a 2160 × 3840 master.

**Places.** Coordinates are found by name. The built-in list covers about 300 major cities, landmarks and airport codes (`LIS`, `JFK`, `KTM`), with accents and case ignored. Add `, Country` to pick between namesakes, such as `San Jose, Costa Rica`. Each leg starts where the previous one ended. For anywhere else, add a `places.csv` next to your sheet with `name,lat,lon` columns, or pass `--lookup online` to ask OpenStreetMap. Online lookup sends only the place names, is cached locally and adds the required credit to `caption.txt`. Run `python scripts/reel.py fill trip.csv` to write `trip-filled.csv` with every coordinate shown, so you can review or adjust it.

**Photos.** `--auto-photos` reads each photo's capture date and GPS position and adds up to `--per-stop` photos (default 2) to the matching stop, spread across the visit. Photos already named in the sheet stay where you put them. Photos with no date or location, or whose date and location disagree with the sheet, are skipped and listed in `check.json`. Nothing leaves your computer.

### Style options

| Option | Choices |
| --- | --- |
| `--quality` | `preview` (540p, quick), `hd` (1080p, default), `4k` |
| `--format` | `9:16` Reels, TikTok and Shorts (default), `4:5` feed post, `1:1` square, `16:9` YouTube |
| `--theme` | `classic`, `sunset`, `ocean`, `mono` |
| `--fps` | `30` (default) or `60` for smoother motion |
| `--tag`, `--ending` | Title text, and a verified closing line such as `"12 months · 8 countries"` |
| `--unit` | `mi` (default) or `km` |
| `--audio` | Local music you have permission to use. Short tracks are padded with silence. |
| `--stills` | One JPEG per stop instead of a video, for a quick review |
| `--jobs` | Frames rendered in parallel. Defaults to one less than your CPU cores, up to 8. |

### Full sheet columns

All columns from the original format still work, so existing sheets render as before.

| Column | How to fill it in |
| --- | --- |
| date | Local date, such as `2026-07-25`. Rows must be in order. |
| origin, destination | Short place names. Keep spellings consistent. |
| mode | `flight`, `drive`, `train`, `bus`, `ferry`, `walk` or `stay`. Blank means `stay` when origin and destination match. |
| photos | Optional. Use a vertical bar between files, such as <code>bridge.jpg&#124;night.jpg</code>. |
| captions | Same number and order as photos, separated by vertical bars. Leave blank to use the destination. |
| via | Optional intermediate latitude and longitude pairs, such as <code>39.74 -8.81&#124;40.21 -8.43</code>. These shape the route. Give a place its own row to display its name. |
| from_lat, from_lon, to_lat, to_lon | Optional decimal degrees. South and west are negative. Filled-in values always win over lookups. |
| seconds | Blank for automatic pacing. Minimum 2.2 seconds and at least 1.45 seconds plus 1.25 per photo. The intro and outro add 6.6 seconds total. |

### Step by step

The original commands still work when you want full control over each step:

```sh
python scripts/reel.py ../my-travel/trip.csv --photos ../my-travel/photos --check
python scripts/fetch_map.py full ../my-travel/world.jpg
python scripts/fetch_map.py fonts
python scripts/reel.py ../my-travel/trip.csv --photos ../my-travel/photos --map ../my-travel/world.jpg --width 540 --out ../my-travel/stills --stills
python scripts/reel.py ../my-travel/trip.csv --photos ../my-travel/photos --map ../my-travel/world.jpg --tag "Travel with Alex" --unit km --width 1080 --out ../my-travel/reel
```

### What to check

- The distance counter sums great-circle segments through your supplied points. It cannot recover actual road mileage, flight paths or missing stops. Add waypoints for bridges, shorelines and turns. Split very long routes into legs.
- The NASA map is a historical composite, not live satellite footage or street-level imagery. The global JPEG can look soft at city scale. The 4K frame uses native graphics, user photos and a resampled map layer. Use `--credit` to supply proper attribution if you use another 2:1 equirectangular world JPEG.
- The full map download is about 26 MiB. A 1080p render uses about 5 GB of RAM with the default parallel rendering. On smaller machines start with `--quality preview` or pass `--jobs 2`. No GPU is required.
- The local renderer reads local files. Only the map and font download contacts NASA and GitHub, and only `--lookup online` contacts OpenStreetMap. Your chat provider handles any files you upload to that provider. Keep original photos, locations, API keys and private output folders out of GitHub.

## Development

Run `python -m unittest discover -s tests -v` for the offline tests. Run `python tools/portable.py` to refresh the standalone Markdown in `dist/` after editing the skill, then copy it into `downloads/`. Run `python tools/bundle.py` for the minimal upload. The included workflow runs checks and builds the skill artifact on pushes and pull requests. It does not publish a release or process your photos.

## Credits and license

**Creator and maintainer** · [Somnath Luitel](https://github.com/shreesomnath)

Independent open-source project—not affiliated with OpenAI, Anthropic or Google.

The original software and documentation are available under the [MIT License](LICENSE). Keep the copyright and permission notice with copies or substantial portions of the software. You retain your rights to your own images. Third-party materials have their own terms.

Typography uses [Fraunces](https://fonts.google.com/specimen/Fraunces), [Caveat](https://fonts.google.com/specimen/Caveat), [Barlow Condensed](https://fonts.google.com/specimen/Barlow+Condensed), [DM Sans](https://fonts.google.com/specimen/DM+Sans) and [Playfair Display](https://fonts.google.com/specimen/Playfair+Display) under the SIL Open Font License, downloaded at render time rather than redistributed. Optional place lookup uses [OpenStreetMap](https://www.openstreetmap.org/copyright) data © OpenStreetMap contributors (ODbL).

Map imagery comes from [NASA Earth Observatory, Blue Marble Next Generation](https://science.nasa.gov/earth/earth-observatory/blue-marble-next-generation/base-topography-bathymetry/) with topography and bathymetry, July 2004. Example postcards use NASA Johnson Space Center astronaut photography of the [Iberian Peninsula](https://science.nasa.gov/earth/earth-observatory/iberian-peninsula-at-night-76777/), [London](https://science.nasa.gov/earth/earth-observatory/london-united-kingdom-5481/) and [Paris](https://science.nasa.gov/earth/earth-observatory/paris-france-8479/). No endorsement is implied. Preserve applicable image and music credits when sharing a video.
