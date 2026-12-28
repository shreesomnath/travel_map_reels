"""Download one known NASA Blue Marble image. Send no personal inputs.

Part of Travel Map Reels, created by Somnath Luitel.
"""
import argparse
import hashlib
from pathlib import Path
from urllib.request import urlopen

ROOT = ("https://assets.science.nasa.gov/content/dam/science/esd/eo/images/bmng/"
        "bmng-topography-bathymetry/july/world.topo.bathy.200407.3x")
SOURCES = {
    "preview": ("5400x2700.jpg", "4f4240673a3a1b173d61b92ca4b07bac5fd17059ea5f725ba6da5a9c5386b7ba"),
    "full": ("21600x10800.jpg", "d225f1f35a6448a4d1d8f6de6e48f3433e470085b70a35800e64f384f269a7b0"),
}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("quality", choices=SOURCES)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    name, expected = SOURCES[args.quality]
    if args.output.exists():
        if hashlib.sha256(args.output.read_bytes()).hexdigest() == expected:
            print("Verified existing map", args.output)
            return
        p.error("The output already exists with different contents. Choose a fresh filename.")
    with urlopen(ROOT + name, timeout=100) as response:
        data = response.read(32*1024*1024)
    if hashlib.sha256(data).hexdigest() != expected:
        p.error("Unexpected map bytes. Verify the current NASA source before using it.")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("xb") as stream:
        stream.write(data)
    print("Verified NASA JPEG", args.output)


if __name__ == "__main__":
    main()
