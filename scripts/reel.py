"""Travel Map Reels. Created by Somnath Luitel. Local rendering with Pillow, NumPy and FFmpeg.

Quick start:   python scripts/reel.py make trip.csv
Fill a sheet:  python scripts/reel.py fill trip.csv
Classic flags: python scripts/reel.py trip.csv --map world.jpg --out reel
"""
from __future__ import annotations
import argparse
import csv
import datetime as dt
import json
import math
import os
import queue
import shutil
import subprocess
import sys
import threading
import time
from collections import Counter, deque
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fetch_map  # noqa: E402
import reel_photos  # noqa: E402
from reel_places import OSM_CREDIT, Places, key  # noqa: E402

try:
    from pillow_heif import register_heif_opener
    register_heif_opener()
except ImportError:
    pass

THEMES = {
    "classic": ("#ffda88", "#fff9ee", "#030915",
                ["#ffda88", "#79efd2", "#ffa18c", "#82d9ff", "#eeacfc", "#c1ef8b"]),
    "sunset": ("#ffc27a", "#fff4ea", "#14070f",
               ["#ffc27a", "#ff7f8e", "#ffe08a", "#c99bff", "#ff9a62", "#f4e88a"]),
    "ocean": ("#9fe8ff", "#f2fbff", "#020f19",
              ["#9fe8ff", "#62f5c8", "#86a9ff", "#c4f3ff", "#53d6c6", "#b3caff"]),
    "mono": ("#ffffff", "#ffffff", "#060606",
             ["#ffffff", "#dddddd", "#c4c4c4", "#eeeeee", "#d2d2d2", "#f6f6f6"]),
}
GOLD, WHITE, NIGHT, COLORS = THEMES["classic"]
# role: (cached open font, variable axes, Fontconfig fallback)
FONTS = dict(
    title=("Fraunces.ttf", {"weight": 700, "optical size": 96, "softness": 40, "wonky": 0},
           "Fraunces:style=Bold"),
    pen=("Caveat.ttf", {"weight": 700}, "Caveat:style=Bold"),
    label=("BarlowCondensed-Bold.ttf", {}, "Barlow Condensed:style=Bold"),
    body=("DMSans.ttf", {"weight": 700, "optical size": 24}, "DM Sans:style=Bold"),
    italic=("PlayfairDisplay-Italic.ttf", {"weight": 700}, "Playfair Display:style=Bold Italic"))
NASA = ("NASA Earth Observatory, Blue Marble Next Generation, July 2004, "
        "with topography and bathymetry. https://science.nasa.gov/earth/"
        "earth-observatory/blue-marble-next-generation/base-topography-bathymetry/")
FPS = 30
INTRO, END = 3.0, 3.6
ASPECTS = {"9:16": (9, 16), "4:5": (4, 5), "1:1": (1, 1), "16:9": (16, 9)}
QUALITY = {"preview": (540, "preview"), "hd": (1080, "full"), "4k": (2160, "full")}
HEADER = ["date", "origin", "destination", "mode", "photos", "captions", "via",
          "from_lat", "from_lon", "to_lat", "to_lon", "seconds"]
MODES = ("flight", "drive", "train", "bus", "ferry", "walk", "stay")
PLURAL = dict(flight="flights", drive="drives", train="trains", bus="buses",
              ferry="ferries", walk="walks", stay="stays")
SS = 2  # supersampling for smooth route lines


def apply_theme(name):
    global GOLD, WHITE, NIGHT, COLORS
    GOLD, WHITE, NIGHT, COLORS = THEMES[name]


def frame_size(short, aspect):
    a, b = ASPECTS[aspect]
    long = round(short*max(a, b)/min(a, b)/2)*2
    return (short, long) if a <= b else (long, short)


def ease(x):
    x = min(1., max(0., x))
    return x*x*(3-2*x)


def unit(a):
    return a / np.maximum(1e-12, np.linalg.norm(a, axis=-1, keepdims=True))


def point(lat, lon):
    lat, lon = float(lat), float(lon)
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError("Invalid latitude or longitude")
    y, x = np.radians([lat, lon])
    return np.array([np.cos(y)*np.cos(x), np.cos(y)*np.sin(x), np.sin(y)])


def basis(center):
    x, y, z = center
    lon = math.atan2(y, x)
    east = np.array([-math.sin(lon), math.cos(lon), 0.])
    return np.stack([east, np.cross(east, center), center], axis=1)


def arc(nodes):
    # Interpolate by distance on a sphere, including across the date line.
    p = np.array(nodes)
    a = np.arctan2(np.linalg.norm(np.cross(p[:-1],p[1:]),axis=1), (p[1:]*p[:-1]).sum(axis=1))
    if np.any(a > math.pi - .00001):
        raise ValueError("Add a waypoint to resolve an antipodal route")
    d = np.r_[0., np.cumsum(a)]
    q = np.linspace(0, d[-1], 241)
    i = np.clip(np.searchsorted(d, q, side="right")-1, 0, len(a)-1)
    u = (q-d[i]) / np.maximum(1.e-12, a[i])
    k = np.maximum(a[i], .000001)
    pts = unit(np.sin((1-u)*k)[:, None]*p[i] + np.sin(u*k)[:, None]*p[i+1])
    return pts, d[-1]*6371.0088


def fit(points, wide=.035):
    """Camera center and zoom that frame these unit vectors, or None if too wide."""
    center = unit(points.mean(0))
    local = points @ basis(center)
    if min(local[:, 2]) < wide:
        return None
    return center, min(25500, 355/max(.01, abs(local[:, 0]).max()),
                       350/max(.01, abs(local[:, 1]).max()))


def split(value):
    return [s.strip() for s in value.split("|") if s.strip()]


def read_records(file):
    """Read the sheet as (row number, dict) pairs. Only date, origin, destination and mode are required."""
    records = []
    with Path(file).open(encoding="utf-8-sig", newline="") as stream:
        for num, raw in enumerate(csv.DictReader(stream), 2):
            if not any((v or "").strip() for k, v in raw.items() if k is not None):
                continue
            if None in raw:
                raise ValueError(f"Row {num} — Extra columns. Quote text containing commas")
            records.append((num, {k.strip().lower(): (v or "").strip() for k, v in raw.items()}))
    if not records:
        raise ValueError("No itinerary rows")
    return records


def resolve(records, places=None):
    """Fill missing coordinates in place. Returns a list of looked-up places for review."""
    places = places or Places()
    found, prev = {}, None
    for num, r in records:
        try:
            r["mode"] = (r.get("mode") or ("stay" if key(r.get("origin", "")) ==
                         key(r.get("destination", "")) else "")).lower()
            for side, name in (("from", r.get("origin", "")), ("to", r.get("destination", ""))):
                lat, lon = r.get(side+"_lat", ""), r.get(side+"_lon", "")
                if lat and lon:
                    continue
                if lat or lon:
                    raise ValueError(f"Fill both {side}_lat and {side}_lon, or neither")
                if not name:
                    raise ValueError("Missing place name")
                if side == "from" and prev and key(name) == key(prev["destination"]):
                    lat, lon = prev["to_lat"], prev["to_lon"]
                elif side == "to" and key(name) == key(r.get("origin", "")):
                    lat, lon = r["from_lat"], r["from_lon"]
                else:
                    y, x, source = places.find(name)
                    lat, lon = f"{y:.4f}", f"{x:.4f}"
                    found[name] = dict(lat=y, lon=x, source=source)
                r[side+"_lat"], r[side+"_lon"] = lat, lon
        except ValueError as e:
            raise ValueError(f"Row {num} — {e}") from e
        prev = r
    return found


def build_rows(records, folder):
    rows, issues, seen = [], [], set()
    last_date = None
    folder = Path(folder)
    for num, r in records:
        try:
            date = dt.date.fromisoformat(r.get("date", ""))
            if last_date and date < last_date:
                raise ValueError("Rows must be chronological")
            last_date = date
            if not r.get("origin") or not r.get("destination"):
                raise ValueError("Missing place name")
            mode = r.get("mode", "").lower()
            if mode not in MODES:
                raise ValueError("Unknown mode " + mode if mode else "Missing mode")
            nodes = [point(r["from_lat"], r["from_lon"])]
            nodes += [point(*pair.split()) for pair in split(r.get("via", ""))]
            nodes.append(point(r["to_lat"], r["to_lon"]))
            route, km = arc(nodes)
            if mode == "stay" and km > .1:
                raise ValueError("A stay needs identical endpoints")
            if km < .01 and mode != "stay":
                raise ValueError("Use stay for identical points or add waypoints")
            if rows and np.linalg.norm(rows[-1]["route"][-1]-nodes[0])*6371 > 3:
                issues.append(f"Check discontinuity before row {num}. No connecting trip inferred.")
            camera = fit(route)
            if camera is None:
                raise ValueError("Split this wide route into shorter legs")
            photos = split(r.get("photos", ""))
            caps = split(r.get("captions", ""))
            if caps and len(caps) != len(photos):
                raise ValueError("Use one caption per photo or leave captions blank")
            pictures = []
            for j, name in enumerate(photos):
                path = (folder/name).resolve()
                if not path.is_relative_to(folder.resolve()) or not path.is_file():
                    raise ValueError("Missing or invalid photo " + name)
                with Image.open(path) as im:
                    im.load()
                    if min(im.size) < 750:
                        issues.append("Small source image " + name)
                if path in seen:
                    issues.append("Repeated photo " + name)
                seen.add(path)
                pictures.append((path, caps[j] if caps else r["destination"]))
            secs = float(r.get("seconds") or (2.55 + 1.55*len(photos)))
            if not 2.2 <= secs <= 180 or (secs-1.45+1e-8) < 1.25*len(photos):
                raise ValueError("Allow 1.45 s for arrival plus 1.25 s per image, minimum 2.2 s")
            rows.append(dict(date=date, start=r["origin"], end=r["destination"],
                             mode=mode, route=route, km=km, camera=camera,
                             photos=pictures, seconds=round(secs*FPS)/FPS))
        except Exception as e:
            raise ValueError(f"Row {num} — {e}") from e
    if folder.is_dir():
        for p in sorted(folder.rglob("*")):
            if p.suffix.lower() in reel_photos.EXTENSIONS and p.resolve() not in seen:
                issues.append("Unused image " + str(p.relative_to(folder)))
    return rows, issues


def load_table(file, folder, places=None):
    records = read_records(file)
    resolve(records, places)
    return build_rows(records, folder)


def write_records(records, path):
    with Path(path).open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=HEADER, extrasaction="ignore")
        writer.writeheader()
        for _, r in records:
            writer.writerow({k: r.get(k, "") for k in HEADER})


@lru_cache(None)
def font_spec(role):
    name, axes, pattern = FONTS[role]
    cached = fetch_map.cache_dir()/"fonts"/name
    if cached.is_file():
        return str(cached), axes
    if shutil.which("fc-match"):
        path = subprocess.check_output(["fc-match", "-f", "%{file}", pattern], text=True)
        if path:
            return path, {}
    return "DejaVuSans-Bold.ttf", {}


def font_path(role):
    return font_spec(role)[0]


@lru_cache(700)
def _font(role, size, thread):
    path, axes = font_spec(role)
    try:
        f = ImageFont.truetype(path, max(1, size))
    except OSError:
        return ImageFont.load_default(size=max(1, size))
    if axes:
        try:
            values = []
            for axis in f.get_variation_axes():
                label = axis["name"].decode() if isinstance(axis["name"], bytes) else axis["name"]
                want = axes.get(label.lower(), axis["default"])
                values.append(min(axis["maximum"], max(axis["minimum"], want)))
            f.set_variation_by_axes(values)
        except (OSError, ValueError, KeyError):
            pass
    return f


def font(role, size):
    # FreeType faces are not shared between render threads.
    return _font(role, size, threading.get_ident())


def camera_between(a, b, f):
    # Move around the sphere and pull back when changing regions.
    a0, ra = a
    b0, rb = b
    angle = math.acos(np.clip(a0 @ b0, -1, 1))
    if angle < .00001:
        v = a0
    else:
        axis = b0 - (a0 @ b0)*a0
        tangent = unit(axis) if np.linalg.norm(axis) > 1e-7 else basis(a0)[:, 0]
        v = a0*math.cos(f*angle) + tangent*math.sin(f*angle)
    radius = ra**(1-f)*rb**f
    return v, max(433., radius / (1+math.sin(math.pi*f)**2*angle*min(ra,rb)/780))


def read_world(path):
    # Permit large NASA JPEGs only here, never relax limits on personal images.
    limit = Image.MAX_IMAGE_PIXELS
    try:
        Image.MAX_IMAGE_PIXELS = 235000000
        with Image.open(path) as im:
            if im.width != 2*im.height or im.width > 21600 or im.width < 2048:
                raise ValueError("Supply a 2:1 longitude-latitude map, 2048 to 21600 px wide")
            im.load()
            return im if im.mode == "RGB" else im.convert("RGB")
    finally:
        Image.MAX_IMAGE_PIXELS = limit


# Gentle S-curve: deeper oceans and shadows, brighter land, no clipping.
GRADE = [round(255*(x/255 - .045*math.sin(2*math.pi*x/255))) for x in range(256)]


class Earth:
    """Shared, read-only globe painter. Safe to use from several render threads."""

    def __init__(self, path, w, h):
        self.map = read_world(path)
        k = min(1, 1080/min(w, h))
        self.w, self.h = round(w*k), round(h*k)
        self.dpp = 1920/self.h               # design units per painted pixel
        self.cx = 960*w/h                    # design x of the globe center
        self.large = None
        self.lock = threading.Lock()
        self.small = np.array(self.map.resize((3600, 1800), Image.Resampling.LANCZOS))
        self.step = 24
        self.i = np.arange(0, self.w+self.step, self.step).clip(0, self.w)
        self.j = np.arange(0, self.h+self.step, self.step).clip(0, self.h)
        self.rects = [(int(x),int(y),int(x2),int(y2))
                      for y,y2 in zip(self.j,self.j[1:]) for x,x2 in zip(self.i,self.i[1:])]
        ry, rx = np.ogrid[:self.h,:self.w]
        self.yy = ((ry+.5)*self.dpp-918).astype("f")
        self.xx = ((rx+.5)*self.dpp-self.cx).astype("f")
        rng = np.random.default_rng(2026)
        stars = round(1150*self.w*self.h/(1080*1920))
        self.sky = np.zeros((self.h,self.w,3), dtype="uint8")
        self.sky[:] = [2,6,15]
        self.sky[rng.integers(self.h,size=stars),rng.integers(self.w,size=stars)] = rng.integers(30,148,(stars,1))

    def grade(self, im, zoomed):
        im = im.point(GRADE*3)
        im = ImageEnhance.Color(im).enhance(1.16)
        if zoomed:
            im = im.filter(ImageFilter.UnsharpMask(radius=1.6, percent=70, threshold=2))
        return im

    def paint(self, center, radius):
        size = (self.w, self.h)
        lon = math.atan2(center[1], center[0])
        sn, cs = center[2], math.hypot(*center[:2])
        def uv(x, y, z, w):
            u = .5 + (lon + np.arctan2(x, z*cs+y*sn))/(2*math.pi)
            v = .5 - np.arcsin(np.clip(z*sn-y*cs,-1,1))/math.pi
            return (u % 1)*w, v*w*.5
        if radius > 1390 and abs(center[2]) < .995:
            # Fast adaptive mesh for local views. Fall back at seams.
            x = (self.i[None,:]*self.dpp-self.cx)/radius
            y = (self.j[:,None]*self.dpp-918)/radius
            z = np.sqrt(np.maximum(0,1-x*x-y*y))
            u,v = uv(x,y,z,self.map.width)
            if np.ptp(u) < self.map.width*.5:
                pts = np.stack([u,v],-1)
                quads = np.concatenate([pts[:-1,:-1],pts[1:,:-1],pts[1:,1:],pts[:-1,1:]],2)
                im = self.map.transform(size, Image.Transform.MESH,
                    list(zip(self.rects,quads.reshape(-1,8).tolist())),
                    Image.Resampling.BILINEAR)
                return self.grade(im.point(lambda c: c*.88), True)
        x,y = self.xx/radius,self.yy/radius
        d = 1-x*x-y*y
        z = np.sqrt(np.maximum(0,d))
        if radius > 1390:
            with self.lock:
                if self.large is None:
                    self.large = np.array(self.map)
        source = self.small if radius <= 1390 else self.large
        u,v = uv(x,y,z,source.shape[1])
        color = source[v.astype("i").clip(0,source.shape[0]-1),u.astype("i")%source.shape[1]]
        rim = (1-z)**3
        light = (.49+.41*z-.13*x-.10*y).clip(.25,1)
        halo = np.exp(np.minimum(0,d*radius*.022))
        out = np.empty_like(color)
        for j, blue in enumerate([70,154,244]):
            sky = self.sky[:,:,j]+halo*(.36+.35*halo**4)*blue
            out[:,:,j] = np.where(d>=0,color[:,:,j]*light+rim*blue,sky).clip(0,255)
        return self.grade(Image.fromarray(out), False)


class Film:
    def __init__(self, args, rows, earth=None):
        self.args, self.rows = args, rows
        self.w, self.h = frame_size(args.width, args.format)
        self.s = self.h/1920
        self.ox = (960*self.w/self.h) - 540  # extra design width on each side
        self.earth = earth or Earth(args.map, self.w, self.h)
        self.times = INTRO + np.cumsum([0]+[r["seconds"] for r in rows])
        self.distance = np.cumsum([0]+[r["km"] for r in rows])
        self.duration = self.times[-1] + END
        self.factor = 1 if args.unit == "km" else 1/1.609344
        self.dates = [r["date"] for r in rows]
        self.year = str(self.dates[0].year)
        if self.dates[-1].year != self.dates[0].year:
            self.year += "–" + str(self.dates[-1].year)
        self.hero = (rows[0]["route"][0], 445.)
        whole = fit(np.vstack([r["route"] for r in rows]))
        if whole and whole[1] > 469:
            self.finale = (whole[0], whole[1]*.9)
        else:
            self.finale = (unit(rows[-1]["route"][-1]+.6*rows[0]["route"][0]), 469.)
        counts = Counter(r["mode"] for r in rows)
        self.modes = "   ·   ".join(f"{n} {(PLURAL[m] if n > 1 else m).upper()}"
                                   for m, n in counts.most_common())
        y = np.linspace(0,1,self.h)[:,None]
        x = np.linspace(-1,1,self.w)[None,:]*self.w/self.h*1.6
        vertical = np.interp(y,[0,.14,.30,.56,.69,.79,.99],[234,161,15,8,88,220,246])
        radial = np.clip((np.hypot(x, (y-.48)*1.8)-.55)*150, 0, 120)
        self.shade = Image.fromarray(np.maximum(vertical, radial).astype("uint8"))
        self.night = Image.new("RGB",(self.w,self.h),NIGHT)

    # Drawing primitives take design coordinates: 1080 wide column, 1920 tall.
    def xy(self, points, k=1.):
        p = np.asarray(points, dtype=float).reshape(-1, 2) + [self.ox, 0]
        return [tuple(q) for q in p*self.s*k]

    def text(self, x, y, text, size, role="body", color=WHITE, width=890, border=0, pill=False):
        f = font(role,round(size*self.s))
        fit_ = min(1, width*self.s/max(1, f.getlength(text)))
        if fit_ < 1:
            f = font(role,max(1,int(size*self.s*fit_)))
        (px, py), = self.xy([x, y])
        if pill:
            l, t, r, b = self.t.textbbox((px, py), text, font=f, anchor="mm")
            pad = 12*self.s
            self.t.rounded_rectangle((l-pad, t-pad*.6, r+pad, b+pad*.6), radius=(b-t)/2+pad*.6,
                                     fill=NIGHT+"a8")
        self.t.text((px, py),text,font=f,fill=color,anchor="mm",
                    stroke_width=round(border*self.s),stroke_fill=NIGHT)

    def line(self, points, color, width):
        self.d.line(self.xy(points, SS), fill=color, width=max(1,round(width*self.s*SS)), joint="curve")

    def flat(self, points, color, width):
        self.t.line(self.xy(points), fill=color, width=max(1,round(width*self.s)), joint="curve")

    def dot(self, p, radius, color):
        (x, y), = self.xy(p, SS)
        a = radius*self.s*SS
        self.d.ellipse((x-a,y-a,x+a,y+a),fill=color)

    def glow(self, points, color, width):
        pts = self.xy(points, .25)
        if len(pts) == 1:
            (x, y), a = pts[0], width*self.s*.125
            self.gd.ellipse((x-a, y-a, x+a, y+a), fill=color)
        else:
            self.gd.line(pts, fill=color, width=max(1, round(width*self.s*.25)), joint="curve")
        self.glowing = True

    def begin(self, image):
        self.image = image
        self.t = ImageDraw.Draw(self.image, "RGBA")
        self.layer = Image.new("RGBA", (self.w*SS, self.h*SS))
        self.d = ImageDraw.Draw(self.layer)
        self.halo = Image.new("RGB", (max(1, self.w//4), max(1, self.h//4)))
        self.gd = ImageDraw.Draw(self.halo)
        self.glowing = False

    def flush(self):
        if self.glowing:
            soft = self.halo.filter(ImageFilter.GaussianBlur(3.2*self.s))
            soft = soft.resize((self.w, self.h), Image.Resampling.BILINEAR)
            self.image = ImageChops.screen(self.image, soft)
            self.t = ImageDraw.Draw(self.image, "RGBA")
        bbox = self.layer.getbbox()
        if bbox:
            small = self.layer.convert("RGBa").reduce(SS).convert("RGBA")
            self.image.paste(small.convert("RGB"), (0, 0), small.getchannel("A"))

    @lru_cache(48)
    def card(self, path, label, side):
        width = round(518*self.s)
        with Image.open(path) as f:
            f.draft("RGB",(width*2,width*2))
            pic = ImageOps.exif_transpose(f).convert("RGB")
        pic.thumbnail((width,round(529*self.s)),Image.Resampling.LANCZOS)
        m = round(self.s*10)
        w,h = pic.width+2*m, pic.height+round(77*self.s)
        frame = Image.new("RGBA",(w,h),WHITE)
        frame.paste(pic,(m,m))
        f = font("pen",round(43*self.s))
        f = font("pen",int(43*self.s*min(1,(w-2*m)/max(1,f.getlength(label)))))
        ImageDraw.Draw(frame).text((w/2,h-34*self.s),label,font=f,anchor="mm",fill=NIGHT)
        frame = frame.rotate(-side*4,resample=Image.Resampling.BICUBIC,expand=True)
        pad = round(36*self.s)
        plate = Image.new("RGBA",(frame.width+2*pad,frame.height+2*pad))
        plate.paste((0,0,0,145),(pad,pad+int(self.s*10)),frame.getchannel("A"))
        plate = plate.filter(ImageFilter.GaussianBlur(13*self.s))
        plate.alpha_composite(frame,(pad,pad))
        return plate

    def photo(self, item, u, side, offset):
        plate = self.card(*item,side)
        k = ease(u*6)
        fade = min(k,ease((1-u)*6))
        scale = (.89+.1*k+.01*u)*(.72 if offset else 1)
        im = plate.resize((round(plate.width*scale),round(plate.height*scale)),Image.Resampling.BICUBIC)
        if fade<1:
            im.putalpha(im.getchannel("A").point(lambda c:c*fade))
        (x, y), = self.xy([540+side*187, 907+offset+45*(1-k)-17*u])
        self.image.paste(im,(round(x-im.width/2),round(y-im.height/2)),im)

    def vehicle(self, p, vec, mode, color):
        u = unit(vec)
        rotation = np.array([u,[-u[1],u[0]]])
        self.glow([p], color, 70)
        def shape(points, fill):
            xy = np.array(points)@rotation+p
            self.d.polygon(self.xy(xy, SS),fill=fill,outline=NIGHT,width=max(1,round(self.s*3*SS)))
        if mode=="flight":
            shape([(47,0),(37,8),(10,8),(-11,38),(-22,38),(-12,8),(-30,6),
                   (-38,17),(-46,17),(-40,0),(-46,-17),(-38,-17),(-30,-6),(-12,-8),
                   (-22,-38),(-11,-38),(10,-8),(37,-8)],WHITE)
        elif mode in ("drive","train","bus"):
            length = 31 if mode=="drive" else 39
            shape([(-length,-17),(length-8,-17),(length,-10),(length,10),
                   (length-8,17),(-length,17)],WHITE)
            for x in [-19,12]:
                shape([(x,-10),(x+9,-10),(x+9,10),(x,10)],NIGHT)
        elif mode=="ferry":
            shape([(-30,-15),(13,-15),(36,0),(13,15),(-30,15)],WHITE)
        else:
            self.dot(p,15,WHITE)
            self.dot(p,9,color)

    def render(self, t):
        i = int(np.searchsorted(self.times,t,side="right"))-1
        index = max(0,min(len(self.rows)-1,i))
        r = self.rows[index]
        seconds = r["seconds"]
        elapsed = t-self.times[index]
        color = COLORS[index%len(COLORS)]
        intro, end = i<0, i>=len(self.rows)
        if intro:
            cam = camera_between(self.hero,r["camera"],ease((t-1.42)/(INTRO-1.42)))
        elif end:
            cam = camera_between(r["camera"],self.finale,ease((t-self.times[-1])/1.25))
        else:
            prev = self.rows[index-1]["camera"] if index else r["camera"]
            cam = camera_between(prev,r["camera"],ease(elapsed/.54))
        center, radius = cam
        im = self.earth.paint(center,radius)
        im = im.resize((self.w,self.h),Image.Resampling.BICUBIC) if im.size!=(self.w,self.h) else im
        im.paste(self.night,(0,0),self.shade)
        self.begin(im)
        axes = basis(center)
        left, right = -self.ox, 1080+self.ox
        def project(row):
            q = row["route"] @ axes
            xy = q[:,:2]*radius + [540,918]
            if row["mode"]=="flight":
                xy[:,1] -= np.sin(np.linspace(0,np.pi,len(xy)))*min(106,np.linalg.norm(xy[-1]-xy[0])*.13)
            return xy, q[:,2]>0
        def visible(xy, mask, col, weight, glow=None):
            for run in np.split(xy,np.where(np.diff(mask))[0]+1):
                if len(run)>1 and mask[0]:
                    if glow:
                        self.glow(run, glow, weight*5)
                    self.line(run,col,weight)
                mask = mask[len(run):]
        if intro:
            self.dot([540,918],6,WHITE)
            self.glow([[540,918]],GOLD,40)
            self.flush()
            if t < 2.23:
                self.text(540,223,self.args.tag,84,"pen",GOLD)
                self.text(540,355,self.year,168,"title")
                self.text(540,1470,"My travels",75,"title")
                self.text(540,1590,"in motion",117,"italic",GOLD)
            return self.image
        for j, past in enumerate(self.rows[:index+int(end)]):
            xy, on = project(past)
            if np.any(on) and xy[:,0].min()<right and xy[:,0].max()>left and xy[:,1].min()<1900 and xy[:,1].max()>0:
                tint = COLORS[j%len(COLORS)]
                visible(xy,on,tint+("f0" if end else "60"),6 if end else 4, tint if end else None)
                if on[-1]:
                    self.dot(xy[-1],8 if end else 6,WHITE)
                if end and on[0] and j == 0:
                    self.dot(xy[0],8,WHITE)
        if end:
            self.flush()
            if t-self.times[-1] > .76:
                stops = len({s[k].casefold() for s in self.rows for k in ("start","end")})
                self.text(540,250,self.args.ending or f"{stops} places",99,"italic")
                self.text(540,362,f"{round(self.distance[-1]*self.factor):,} estimated {self.args.unit}",58,"title",GOLD)
                self.text(540,440,self.modes,36,"label",WHITE,820)
                self.text(540,1520,self.args.tag,91,"pen",GOLD)
                self.text(540,1620,self.year,46,"label")
            return self.image
        xy,on = project(r)
        move = min(2.25,seconds-.65-1.25*len(r["photos"]))
        progress = ease((elapsed-(.1 if index==0 else .54))/move)
        q = progress*240
        k = min(239,int(q))
        pos = xy[k]*(1-q+k)+xy[k+1]*(q-k)
        labels = []
        if elapsed >= .54 or not index:
            for n in range(0,239,6):
                self.line(xy[n:n+3],WHITE+"90",3)
            trail = np.vstack([xy[:k+1],pos])
            self.glow(trail, color, 30)
            for weight, tint in [(14,color+"55"),(8,color),(2.4,WHITE)]:
                self.line(trail,tint,weight)
            for j in ([240] if r["mode"]=="stay" else [0,240]):
                p = xy[j]
                self.glow([p], color, 46)
                self.dot(p,12.5,NIGHT)
                self.dot(p,10,color)
                self.dot(p,4,WHITE)
                up = -1 if p[1]<918 else 1
                if abs(xy[0,1]-xy[-1,1])<50 and j==0:
                    up = -1 if xy[-1,1]>=918 else 1
                name = r["start"] if j==0 else r["end"]
                # Score both sides against the actual curve, independent of playhead.
                half = min(187,font("body",round(38*self.s)).getlength(name)/self.s/2)
                lx = float(np.clip(p[0],half+33-self.ox,1047-half+self.ox))
                choices = [float(np.clip(p[1]+sign*58,451,1340)) for sign in (up,-up)]
                def clearance(ly):
                    return np.min(np.maximum(abs(xy[:,0]-lx)-half,abs(xy[:,1]-ly)-24))
                ly = choices[0] if clearance(choices[0])>18 else max(choices,key=clearance)
                labels.append((lx, ly, name))
            if progress < .999 and r["mode"]!="stay":
                self.vehicle(pos,xy[k+1]-xy[k],r["mode"],color)
            else:
                self.glow([pos], color, 60+16*math.sin(8*t))
                self.dot(pos,22+8*math.sin(8*t),color+"45")
                self.dot(pos,10,WHITE)
        self.flush()
        for lx, ly, name in labels:
            self.text(lx,ly,name,36,"body",WHITE,374,0,pill=True)
        if r["photos"]:
            start = .54+move-.12
            phase = (elapsed-start)/(seconds-start)*len(r["photos"])
            if phase>=0:
                j = min(int(phase),len(r["photos"])-1)
                # Move a central destination away from the card on short trips.
                side = -1 if xy[-1,0]>=540 else 1
                offset = 0 if abs(xy[-1,1]-918)>280 or abs(xy[-1,0]-540)>178 else (345 if xy[-1,1]<918 else -325)
                self.photo(r["photos"][j],phase-j,side,offset)
        distance = round((self.distance[index]+progress*r["km"])*self.factor)
        self.text(520,250,f"{distance:,}",120,"title")
        self.text(520,353,"EST. "+self.args.unit.upper()+"    /    "+self.year,34,"label",GOLD)
        self.text(520,1440,r["date"].strftime("%b %d").upper()+"    ·    "+r["mode"].upper(),41,"label",color)
        if r["mode"] == "stay":
            self.text(520,1530,r["end"],68,"title")
        else:
            first, second = r["start"], r["end"]
            f = font("title",round(65*self.s))
            ratio = min(1,795*self.s/max(1,f.getlength(first)+f.getlength(second)))
            f = font("title",max(1,int(65*self.s*ratio)))
            a,b = [f.getlength(v)/self.s for v in (first,second)]
            x = 520+(a-b)/2
            self.text(x-49-a/2,1530,first,f.size/self.s,"title")
            self.text(x+49+b/2,1530,second,f.size/self.s,"title")
            self.flat([(x-27,1530),(x+27,1530)],color,5)
            self.flat([(x+10,1514),(x+27,1530),(x+10,1546)],color,5)
        self.flat([(91,1625),(945,1625)],WHITE+"56",5)
        self.flat([(91,1625),(91+854*(index+elapsed/seconds)/len(self.rows),1625)],color,6)
        return self.image


def default_jobs():
    return max(1, min(8, (os.cpu_count() or 2) - 1))


def frames(film, count, jobs):
    """Yield raw frames in order, rendering several at once on worker threads."""
    if jobs <= 1:
        for n in range(count):
            yield film.render(n/FPS).tobytes()
        return
    spare = queue.Queue()
    spare.put(film)
    for _ in range(jobs-1):
        spare.put(Film(film.args, film.rows, film.earth))
    def job(n):
        f = spare.get()
        try:
            return f.render(n/FPS).tobytes()
        finally:
            spare.put(f)
    with ThreadPoolExecutor(jobs) as pool:
        pending = deque()
        for n in range(count):
            pending.append(pool.submit(job, n))
            if len(pending) >= jobs*2:
                yield pending.popleft().result()
        while pending:
            yield pending.popleft().result()


def progress(done, total, began):
    spent = time.monotonic()-began
    rate = done/spent if spent else 0
    left = (total-done)/rate if rate else 0
    note = f"Rendering {done}/{total} frames · {rate:.1f} fps · {left//60:.0f}:{left%60:02.0f} left"
    if sys.stdout.isatty():
        print("\r"+note+"   ", end="" if done < total else "\n", flush=True)
    elif done % (FPS*5) == 0 or done == total:
        print(note, flush=True)


def encode(film, args, target):
    w,h = film.w,film.h
    count = round(film.duration*FPS)
    cmd = ["ffmpeg","-v","error","-nostdin","-n","-f","rawvideo","-pix_fmt","rgb24",
           "-s",f"{w}x{h}","-r",str(FPS),"-i","pipe:0"]
    if args.audio:
        if not args.audio.is_file():
            raise ValueError("Choose a local audio file")
        fade = film.duration-1.4
        cmd += ["-i",str(args.audio.resolve()),"-map","0:v","-map","1:a:0",
                "-af",f"apad,atrim=duration={film.duration},afade=t=in:d=0.2,afade=t=out:st={fade}:d=1.4",
                "-c:a","aac","-b:a","256k"]
    small = min(w, h) <= 540
    cmd += ["-vf","scale=out_color_matrix=bt709,format=yuv420p,setsar=1",
            "-color_primaries","bt709","-color_trc","bt709","-colorspace","bt709",
            "-c:v","libx264","-threads","4","-preset","veryfast" if small else "fast",
            "-crf","20" if small else "17","-movflags","+faststart",str(target.resolve())]
    began = time.monotonic()
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as proc:
        try:
            for n, frame in enumerate(frames(film, count, args.jobs), 1):
                proc.stdin.write(frame)
                progress(n, count, began)
        finally:
            proc.stdin.close()
    if proc.returncode:
        raise RuntimeError("FFmpeg failed. Check input formats and free disk space.")
    info = json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams",
                                               "-of","json",str(target.resolve())]))
    video = next(s for s in info["streams"] if s["codec_type"]=="video")
    if (video["width"],video["height"],int(video["nb_frames"])) != (w,h,count):
        raise RuntimeError("Frame count or dimensions do not match the timeline")
    if args.audio and not any(s["codec_type"]=="audio" for s in info["streams"]):
        raise RuntimeError("Audio track missing")


def add_style_args(parser):
    parser.add_argument("--tag",default="My travel diary",help="Title shown at the start and end")
    parser.add_argument("--ending",help="Short, verified closing line")
    parser.add_argument("--unit",choices=["mi","km"],default="mi")
    parser.add_argument("--format",choices=list(ASPECTS),default="9:16",
                        help="9:16 Reels/TikTok, 4:5 feed, 1:1 square, 16:9 YouTube")
    parser.add_argument("--theme",choices=list(THEMES),default="classic")
    parser.add_argument("--fps",type=int,choices=[30,60],default=30)
    parser.add_argument("--audio",type=Path,help="Local music you have permission to use")
    parser.add_argument("--credit",default=NASA,help="Replace the default for other maps")
    parser.add_argument("--jobs",type=int,default=default_jobs(),help="Frames rendered at once")
    parser.add_argument("--stills",action="store_true",help="Save one still per stop instead of a video")
    parser.add_argument("--lookup",choices=["offline","online"],default="offline",
                        help="online also asks OpenStreetMap for places missing from the built-in list")
    parser.add_argument("--places",type=Path,help="Your own name,lat,lon CSV")
    parser.add_argument("--auto-photos",action="store_true",
                        help="Match photos in the folder to stops by date and GPS")
    parser.add_argument("--per-stop",type=int,default=2,help="Most photos per stop with --auto-photos")


def prepare(args):
    """Read, resolve and validate the sheet. Returns records, rows and the review report."""
    global FPS
    FPS = args.fps
    apply_theme(args.theme)
    places = Places(args.places, online=args.lookup == "online")
    records = read_records(args.csv)
    found = resolve(records, places)
    notes = reel_photos.assign(records, args.photos, args.per_stop) if args.auto_photos else []
    rows, warnings = build_rows(records, args.photos)
    duration = INTRO+END+sum(r["seconds"] for r in rows)
    report = dict(legs=len(rows), photos=sum(len(r["photos"]) for r in rows),
                  seconds=round(duration,2), estimated_km=round(sum(r["km"] for r in rows),2),
                  warnings=warnings)
    if found:
        report["looked_up"] = {k: f"{v['lat']:.4f}, {v['lon']:.4f} ({v['source']})" for k, v in found.items()}
    if notes:
        report["photo_matching"] = notes
    credit = args.credit + ("\n" + OSM_CREDIT if places.used_online else "")
    return records, rows, report, credit


def produce(args, records, rows, report, credit, out):
    if not args.stills and not all(shutil.which(t) for t in ("ffmpeg","ffprobe")):
        raise ValueError("Install FFmpeg and FFprobe, or use --stills")
    out.mkdir(exist_ok=True,parents=True)
    film = Film(args,rows)
    report["fonts"] = {role:Path(font_path(role)).name for role in FONTS}
    report["size"] = f"{film.w}x{film.h} at {FPS} fps"
    (out/"check.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    write_records(records, out/"route.csv")
    (out/"caption.txt").write_text(
        f"{args.tag}  ·  {film.year}\n\n{round(film.distance[-1]*film.factor):,} estimated {args.unit}"
        f" across {len(rows)} stops and travel segments.\n\nMap imagery — {credit}\n",encoding="utf-8")
    film.render(.8).save(out/"cover.jpg",quality=95,subsampling=0)
    if args.stills:
        for n,r in enumerate(rows):
            film.render(film.times[n]+r["seconds"]-.67).save(out/f"stop-{n+1:03d}.jpg",quality=93)
        film.render(film.duration-1).save(out/"closing.jpg",quality=94)
    else:
        encode(film,args,out/"travel.mp4")


def fresh_folder(base):
    out, n = base, 2
    while out.exists() and any(out.iterdir()):
        out = base.with_name(f"{base.name}-{n}")
        n += 1
    return out


def make(argv):
    p = argparse.ArgumentParser(prog=Path(sys.argv[0]).name+" make",
        description="Check the sheet, fetch map and fonts once, then render. Only date, origin, "
                    "destination and mode are required; coordinates are looked up by name.")
    p.add_argument("csv",type=Path)
    p.add_argument("--photos",type=Path,help="Photo folder (default: photos/ next to the sheet)")
    p.add_argument("--quality",choices=list(QUALITY),default="hd",
                   help="preview 540p fast check, hd 1080p Reel, 4k master")
    p.add_argument("--map",type=Path,help="Use this 2:1 world JPEG instead of the NASA download")
    p.add_argument("--out",type=Path,help="Output folder (default: <sheet>-reel, never overwritten)")
    p.add_argument("--check",action="store_true",help="Only check the sheet")
    add_style_args(p)
    args = p.parse_args(argv)
    home = args.csv.resolve().parent
    args.photos = args.photos or home/"photos"
    if args.places is None and (home/"places.csv").is_file():
        args.places = home/"places.csv"
    args.width, quality = QUALITY[args.quality]
    records, rows, report, credit = prepare(args)
    print(json.dumps(report,indent=2))
    if args.check:
        return
    cache = fetch_map.cache_dir()
    if not args.map:
        print(f"Using the NASA {quality} map (downloaded once to {cache/'maps'})", flush=True)
        args.map = fetch_map.fetch(quality, cache/"maps"/f"{quality}.jpg")
    try:
        fetch_map.fetch_fonts()
        font_spec.cache_clear()
    except (OSError, ValueError) as error:
        print("Fonts unavailable, using system fonts:", error, file=sys.stderr)
    out = fresh_folder(args.out or home/f"{args.csv.stem}-reel")
    produce(args, records, rows, report, credit, out)
    name = "stills" if args.stills else "travel.mp4"
    print(f"Done. Open {out/name} — cover.jpg, caption.txt and route.csv are beside it.")


def fill(argv):
    p = argparse.ArgumentParser(prog=Path(sys.argv[0]).name+" fill",
        description="Write a copy of the sheet with every coordinate (and optionally photo) filled in.")
    p.add_argument("csv",type=Path)
    p.add_argument("--out",type=Path,help="Default: <sheet>-filled.csv")
    p.add_argument("--photos",type=Path)
    p.add_argument("--lookup",choices=["offline","online"],default="offline")
    p.add_argument("--places",type=Path)
    p.add_argument("--auto-photos",action="store_true")
    p.add_argument("--per-stop",type=int,default=2)
    args = p.parse_args(argv)
    home = args.csv.resolve().parent
    if args.places is None and (home/"places.csv").is_file():
        args.places = home/"places.csv"
    places = Places(args.places, online=args.lookup == "online")
    records = read_records(args.csv)
    found = resolve(records, places)
    for name, v in found.items():
        print(f"{name}: {v['lat']:.4f}, {v['lon']:.4f} ({v['source']})")
    if args.auto_photos:
        print("\n".join(reel_photos.assign(records, args.photos or home/"photos", args.per_stop)))
    out = args.out or args.csv.with_name(args.csv.stem+"-filled.csv")
    write_records(records, out)
    print("Wrote", out, "— review the coordinates before sharing or rendering.")
    if places.used_online:
        print(OSM_CREDIT)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] in ("make", "fill"):
        return (make if argv[0] == "make" else fill)(argv[1:])
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("csv",type=Path)
    parser.add_argument("--photos",type=Path,default=Path("photos"))
    parser.add_argument("--map",type=Path,help="Trusted full-world NASA JPEG, 2:1")
    parser.add_argument("--width",type=int,choices=[360,540,1080,2160],default=540,
                        help="Short side of the frame")
    parser.add_argument("--out",type=Path,default=Path("preview"))
    parser.add_argument("--check",action="store_true")
    add_style_args(parser)
    args = parser.parse_args(argv)
    records, rows, report, credit = prepare(args)
    print(json.dumps(report,indent=2))
    if args.check:
        return
    if not args.map or not args.map.is_file():
        parser.error("Supply --map with the downloaded world JPEG, or use: reel.py make "+str(args.csv))
    if args.out.exists() and any(args.out.iterdir()):
        parser.error("Choose a new output folder to protect earlier renders")
    produce(args, records, rows, report, credit, args.out)


def cli():
    try:
        main()
    except (ValueError, OSError, RuntimeError) as error:
        raise SystemExit(str(error)) from error


if __name__ == "__main__":
    cli()
