"""Download one known NASA Blue Marble image or the open fonts. Send no personal inputs.

Part of Travel Map Reels, created by Somnath Luitel.
"""
from __future__ import annotations
import argparse
import hashlib
import os
from pathlib import Path
from urllib.request import urlopen

ROOT = ("https://assets.science.nasa.gov/content/dam/science/esd/eo/images/bmng/"
        "bmng-topography-bathymetry/july/world.topo.bathy.200407.3x")
SOURCES = {
    "preview": ("5400x2700.jpg", "4f4240673a3a1b173d61b92ca4b07bac5fd17059ea5f725ba6da5a9c5386b7ba"),
    "full": ("21600x10800.jpg", "d225f1f35a6448a4d1d8f6de6e48f3433e470085b70a35800e64f384f269a7b0"),
}
# SIL Open Font License files from a pinned Google Fonts commit.
FONT_ROOT = "https://raw.githubusercontent.com/google/fonts/d50d12f162efc7bde4ce60f64b03949c56c9f317/ofl/"
FONT_FILES = {
    "Fraunces.ttf": ("fraunces/Fraunces%5BSOFT,WONK,opsz,wght%5D.ttf",
                     "177ff6c0f14e5550a3c624247cd1189611d4eb65d000b14944c63d967958abbb"),
    "Caveat.ttf": ("caveat/Caveat%5Bwght%5D.ttf",
                   "0bdb6b660482d31531b3945849fba5916b3ef8695da7024a9e6b9ee3c4157988"),
    "BarlowCondensed-Bold.ttf": ("barlowcondensed/BarlowCondensed-Bold.ttf",
                                 "e476562ec9c1e16cf16475895b511f08c804f438cc9a9f80a44ea50a0eeb5b65"),
    "DMSans.ttf": ("dmsans/DMSans%5Bopsz,wght%5D.ttf",
                   "8cd08d97e89c24d0aa92edd2f0f4c8ee6195eee9b7c9f154865a58b02f0c1c0d"),
    "PlayfairDisplay-Italic.ttf": ("playfairdisplay/PlayfairDisplay-Italic%5Bwght%5D.ttf",
                                   "a5e26dc5e2e77fb2803a0bf02fd4f81ee136ec8dea863ccdb0c59a263b21378b"),
}


def cache_dir():
    """Private per-user folder for maps, fonts and place lookups."""
    base = os.environ.get("TRAVEL_REELS_CACHE")
    if base:
        return Path(base)
    if os.name == "nt" and os.environ.get("LOCALAPPDATA"):
        return Path(os.environ["LOCALAPPDATA"])/"travel-map-reels"
    return Path(os.environ.get("XDG_CACHE_HOME") or Path.home()/".cache")/"travel-map-reels"


def _download(url, expected, output, limit):
    output = Path(output)
    if output.exists():
        if hashlib.sha256(output.read_bytes()).hexdigest() == expected:
            return output
        raise ValueError(f"{output} already exists with different contents. Choose a fresh filename.")
    with urlopen(url, timeout=100) as response:
        data = response.read(limit)
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError("Unexpected bytes from " + url + ". Verify the source before using it.")
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("xb") as stream:
        stream.write(data)
    return output


def fetch(quality, output):
    name, expected = SOURCES[quality]
    return _download(ROOT + name, expected, output, 32*1024*1024)


def fetch_fonts(folder=None):
    folder = Path(folder or cache_dir()/"fonts")
    for name, (path, expected) in FONT_FILES.items():
        _download(FONT_ROOT + path, expected, folder/name, 4*1024*1024)
    return folder


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("quality", choices=[*SOURCES, "fonts"])
    p.add_argument("output", type=Path, nargs="?", help="Map file, or font folder (default: user cache)")
    args = p.parse_args()
    try:
        if args.quality == "fonts":
            print("Verified fonts in", fetch_fonts(args.output))
        elif not args.output:
            p.error("Choose an output file for the map")
        else:
            print("Verified NASA JPEG", fetch(args.quality, args.output))
    except ValueError as error:
        p.error(str(error))


if __name__ == "__main__":
    main()
