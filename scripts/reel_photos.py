"""Suggest which itinerary stop each photo belongs to. Created by Somnath Luitel.

Uses the capture date and, when present, the GPS position stored in each image. Nothing
leaves the computer. Photos already named in the itinerary are kept as they are.
"""
from __future__ import annotations
import datetime as dt
import math
from pathlib import Path

from PIL import Image

EXTENSIONS = (".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif")


def _degrees(value, ref):
    d, m, s = (float(x) for x in value)
    sign = -1 if str(ref).upper() in ("S", "W") else 1
    return sign*(d + m/60 + s/3600)


def read_exif(path):
    """Return (capture datetime or None, (lat, lon) or None)."""
    try:
        with Image.open(path) as im:
            exif = im.getexif()
    except OSError:
        return None, None
    when = exif.get_ifd(0x8769).get(36867) or exif.get(306)
    try:
        when = dt.datetime.strptime(str(when).strip("\x00 ")[:19], "%Y:%m:%d %H:%M:%S")
    except ValueError:
        when = None
    gps = exif.get_ifd(0x8825)
    try:
        where = (_degrees(gps[2], gps.get(1, "N")), _degrees(gps[4], gps.get(3, "E")))
        if not (-90 <= where[0] <= 90 and -180 <= where[1] <= 180) or where == (0., 0.):
            where = None
    except (KeyError, TypeError, ValueError, ZeroDivisionError):
        where = None
    return when, where


def km_between(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (*a, *b))
    h = math.sin((la2-la1)/2)**2 + math.cos(la1)*math.cos(la2)*math.sin((lo2-lo1)/2)**2
    return 2*6371.0088*math.asin(min(1., math.sqrt(h)))


def _choose(legs, when, where):
    """Pick a leg index, or return (None, reason)."""
    if when:
        day = when.date()
        current = [i for i, leg in enumerate(legs) if leg["date"] <= day]
        if not current:
            return None, "taken before the first itinerary date"
        last = legs[current[-1]]["date"]
        pool = [i for i in current if legs[i]["date"] == last]
        if where:
            near = sorted(range(max(0, pool[0]-1), min(len(legs), pool[-1]+2)),
                          key=lambda i: km_between(where, legs[i]["to"]))
            best = near[0]
            if km_between(where, legs[best]["to"]) > 250:
                return None, "date and location disagree with the itinerary"
            return best, None
        return pool[-1], None
    if where:
        best = min(range(len(legs)), key=lambda i: km_between(where, legs[i]["to"]))
        if km_between(where, legs[best]["to"]) > 150:
            return None, "no stop within 150 km"
        return best, None
    return None, "no capture date or location"


def assign(records, folder, per_stop=2):
    """Fill empty photo slots in resolved CSV records. Returns review notes."""
    folder = Path(folder)
    if not folder.is_dir():
        return ["No photo folder found at " + str(folder)]
    legs, taken = [], set()
    for _, r in records:
        legs.append(dict(date=dt.date.fromisoformat(r["date"]),
                         to=(float(r["to_lat"]), float(r["to_lon"]))))
        taken.update((folder/p).resolve() for p in r.get("photos", "").split("|") if p.strip())
    found = {i: [] for i in range(len(legs))}
    notes = []
    for path in sorted(folder.rglob("*")):
        if path.suffix.lower() not in EXTENSIONS or path.name.startswith(".") or path.resolve() in taken:
            continue
        when, where = read_exif(path)
        index, reason = _choose(legs, when, where)
        name = path.relative_to(folder).as_posix()
        if index is None:
            notes.append(f"Skipped {name}: {reason}")
        else:
            found[index].append((when or dt.datetime.min, name))
    for i, pics in found.items():
        num, r = records[i]
        existing = [p for p in r.get("photos", "").split("|") if p.strip()]
        room = max(0, per_stop - len(existing))
        pics.sort()
        if len(pics) > room:
            # Keep shots spread across the visit rather than the first few.
            keep = [pics[round(k*(len(pics)-1)/max(1, room-1))] for k in range(room)] if room else []
            kept = {name for _, name in keep}
            notes += [f"Not used {name}: stop already has {per_stop} photos"
                      for _, name in pics if name not in kept]
            pics = keep
        if not pics:
            continue
        added = [name for _, name in pics]
        captions = [c for c in r.get("captions", "").split("|") if c.strip()]
        r["photos"] = "|".join(existing + added)
        if captions:
            r["captions"] = "|".join(captions + [r["destination"]]*len(added))
        need = 1.45 + 1.25*(len(existing)+len(added))
        if r.get("seconds") and float(r["seconds"]) < need:
            r["seconds"] = f"{need+.3:.1f}"
        notes.append(f"Row {num} {r['destination']}: added {', '.join(added)}")
    return notes
