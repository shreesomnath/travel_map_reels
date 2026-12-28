"""Make one self-contained Markdown handoff for a chat with file access."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HEADER = """
## Use this single-file edition

This Markdown file includes the complete toolkit in an appendix. For a chat assistant with
a private Python workspace, reconstruct the bundled files there before following the
render steps. Have a human review executable code before running it. To unpack it
locally, save this document as SKILL.md and run the block below from its folder in a
new working directory. The extractor creates only the listed files and refuses to
replace existing files. An assistant without code execution can still prepare the CSV.

```python
from pathlib import Path
import re

text = Path("SKILL.md").read_text(encoding="utf-8")
allowed = {"assets/itinerary.csv", "assets/itinerary-simple.csv", "scripts/requirements.txt",
           "scripts/fetch_map.py", "scripts/reel.py", "scripts/reel_places.py",
           "scripts/reel_photos.py", "LICENSE"}
parts = re.findall(r"^### File — (.+?)\\n\\n```\\w+\\n(.*?)^\x60\x60\x60$", text, re.M | re.S)
if len(parts) != len(allowed) or {key for key, _ in parts} != allowed:
    raise ValueError("Incomplete or altered appendix")
for key, data in parts:
    dest = Path(key)
    if not dest.resolve().is_relative_to(Path.cwd().resolve()):
        raise ValueError(key)
    dest.parent.mkdir(exist_ok=True, parents=True)
    with dest.open("x", encoding="utf-8") as handle:
        handle.write(data)
```

"""
FILES = {"assets/itinerary.csv":"csv", "assets/itinerary-simple.csv":"csv",
         "scripts/requirements.txt":"text", "scripts/fetch_map.py":"python",
         "scripts/reel.py":"python", "scripts/reel_places.py":"python",
         "scripts/reel_photos.py":"python", "LICENSE":"text"}
if __name__ == "__main__":
    text = (ROOT/"SKILL.md").read_text(encoding="utf-8")
    mark = "## Start with"
    text = text.replace(mark,HEADER+mark,1)
    text += "\n## Portable source appendix\n"
    for key, lang in FILES.items():
        text += f"\n### File — {key}\n\n```{lang}\n"
        text += (ROOT/key).read_text(encoding="utf-8").rstrip()+"\n```\n"
    path = ROOT/"dist"/"SKILL.md"
    path.parent.mkdir(exist_ok=True)
    path.write_text(text,encoding="utf-8")
    print(path)
