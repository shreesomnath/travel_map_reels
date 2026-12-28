# Changelog

All notable changes to **Travel Map Reels** are documented in this file.

**Author & Creator:** [Somnath Luitel](https://github.com/shreesomnath)  
**Repository:** [shreesomnath/travel_map_reels](https://github.com/shreesomnath/travel_map_reels)  
**License:** [MIT](LICENSE)

---

## [1.1.0] - 2026-12-27

**Author & Creator:** Somnath Luitel

### Added
- **One-command workflow (`reel.py make`)**: Automatically downloads and checksum-verifies the NASA map and fonts once into the user cache, checks the itinerary, and renders into a fresh output folder without overwriting earlier renders.
- **Built-in place lookup (`scripts/reel_places.py`)**: Resolves ~300 major cities, landmarks, and airport codes (ignoring case and accents), supports `places.csv` overrides, chains each leg from the previous stop, and offers opt-in cached OpenStreetMap lookup (`--lookup online`).
- **`fill` command**: Writes `trip-filled.csv` with resolved coordinates so routes can be reviewed or adjusted before rendering.
- **Automatic photo matching (`scripts/reel_photos.py`, `--auto-photos`)**: Matches local photos to itinerary stops using EXIF capture date and GPS position (controlled with `--per-stop`, default 2) while skipping and logging unmatched images in `check.json`.
- **Minimal itinerary example (`assets/itinerary-simple.csv`)**: Only `date`, `origin`, `destination`, and `mode` columns are required.
- **Output formats & styling**: Added `4:5`, `1:1`, and `16:9` aspect ratios alongside `9:16`, four color themes (`classic`, `sunset`, `ocean`, `mono`), and `30` / `60` fps options.
- **Packaging (`pyproject.toml`)**: Installs the `travel-reel` CLI entry point (`python -m pip install .`).
- **Tests (`tests/test_routes.py`)**: Expanded from 6 to 11 offline unit tests covering aliases/accents, name-only itineraries, `places.csv` overrides, photo matching, formats, and themes.

### Changed
- **Visual polish (`scripts/reel.py`)**: Auto-fetched SIL Open Font License typography (checksum-pinned), anti-aliased glowing routes, graded and sharpened map imagery, vignette, label pills, and an ending view framing the entire trip with a per-mode summary.
- **Rendering speed**: Added multi-threaded frame rendering (`--jobs`, defaulting to CPU cores minus one, up to 8) with progress and ETA reporting (~3.3× faster on 8 cores).
- **Map & font caching (`scripts/fetch_map.py`)**: Added font fetching (`fetch_map.py fonts`) and reusable local caching.
- **Skill packaging (`tools/bundle.py`, `tools/portable.py`, `downloads/SKILL.md`)**: Updated bundles to include `assets/itinerary-simple.csv`, `scripts/reel_places.py`, and `scripts/reel_photos.py`, and regenerated the single-file `downloads/SKILL.md`.
- **Documentation (`README.md`, `SKILL.md`)**: Rewrote quick start and options docs around the new `make` workflow, place lookups, photo matching, formats, and themes.

---

## [1.0.0] - 2026-12-27

**Author & Creator:** Somnath Luitel

### Added
- Initial release of **Travel Map Reels** with local Python + Pillow + NumPy + FFmpeg rendering over NASA Blue Marble imagery.
- Animated globe-to-region camera moves, route trails, vehicle icons, photo postcards, cover JPEG, caption generation, and `check.json` validation.
- Portable `SKILL.md` workflow, single-file edition (`downloads/SKILL.md`), bundle script (`tools/bundle.py`), offline route tests, and GitHub Actions check workflow.
