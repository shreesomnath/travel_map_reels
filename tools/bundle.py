"""Create a minimal skill upload from a fixed, audited list of sources."""
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
FILES = ("SKILL.md", "LICENSE", "assets/itinerary.csv", "assets/itinerary-simple.csv",
         "scripts/requirements.txt", "scripts/reel.py", "scripts/fetch_map.py",
         "scripts/reel_places.py", "scripts/reel_photos.py")


def build():
    dest = ROOT/"dist"/"travel-map-reels.zip"
    dest.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(dest, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for name in FILES:
            file = ROOT/name
            if not file.resolve().is_relative_to(ROOT) or file.is_symlink():
                raise ValueError(name)
            z.write(file,"travel-map-reels/"+name)
    print(dest)


if __name__ == "__main__":
    build()
