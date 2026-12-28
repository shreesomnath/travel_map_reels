"""Offline tests. Run python -m unittest discover -s tests."""
import csv
import os
import sys
import tempfile
import unittest
from pathlib import Path
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import reel
import reel_photos
from reel_places import Places


class RouteTests(unittest.TestCase):
    def test_short_way_across_date_line(self):
        pts, km = reel.arc([reel.point(0,179),reel.point(0,-179)])
        self.assertAlmostEqual(km,222.39,places=1)
        self.assertLess(pts[120,0],-.9999)
        np.testing.assert_allclose(np.linalg.norm(pts,axis=1),1)

    def test_waypoints_add_distance(self):
        a,b,c = reel.point(0,0),reel.point(1,1),reel.point(0,2)
        self.assertGreater(reel.arc([a,b,c])[1],reel.arc([a,c])[1])

    def test_invalid_coordinates(self):
        for lat,lon in [(91,0),(-94,20),(0,181),(float("nan"),1)]:
            with self.assertRaises(ValueError):
                reel.point(lat,lon)

    def test_zero_distance(self):
        a = reel.point(47,2)
        pts, km = reel.arc([a,a])
        self.assertLess(km,.001)
        self.assertTrue(np.isfinite(pts).all())

    def test_example(self):
        rows, issues = reel.load_table(ROOT/"assets/itinerary.csv",Path("absent"))
        self.assertEqual(len(rows),4)
        self.assertEqual(issues,[])
        self.assertAlmostEqual(sum(r["km"] for r in rows),7475.33,places=1)

    def test_table_checks(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            folder = path/"photos"
            folder.mkdir()
            Image.new("RGB",(32,32),"white").save(folder/"a.jpg")
            Image.new("RGB",(32,32),"white").save(path/"outside.jpg")
            with (ROOT/"assets/itinerary.csv").open() as f:
                record = next(csv.DictReader(f))
            table = path/"route.csv"
            def parse(**kwargs):
                with table.open("w",newline="") as f:
                    writer = csv.DictWriter(f,fieldnames=list(record))
                    writer.writeheader()
                    writer.writerow({**record,**kwargs})
                return reel.load_table(table,folder)
            self.assertIn("Unused image",parse()[1][0])
            self.assertIn("Small source",parse(photos="a.jpg")[1][0])
            for bad in [dict(mode="teleport"),dict(date="2026-02-31"),dict(photos="../outside.jpg"),
                        dict(photos="missing.jpg"),dict(captions="orphan"),dict(seconds="0.2"),
                        dict(mode="stay"),dict(via="51")]:
                with self.assertRaisesRegex(ValueError,"Row 2"):
                    parse(**bad)


def write(path, rows, header=("date","origin","destination","mode","photos")):
    with path.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    return path


def photo(path, when=None, where=None):
    im = Image.new("RGB", (900, 900), "white")
    exif = Image.Exif()
    if when:
        exif.get_ifd(0x8769)[36867] = when
    if where:
        def dms(v):
            v = abs(v)
            return (int(v), int(v*60 % 60), round(v*3600 % 60, 2))
        exif.get_ifd(0x8825).update({1: "N" if where[0] >= 0 else "S", 2: dms(where[0]),
                                      3: "E" if where[1] >= 0 else "W", 4: dms(where[1])})
    im.save(path, exif=exif)


class EasyInputTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        os.environ["TRAVEL_REELS_CACHE"] = str(self.dir/"cache")

    def tearDown(self):
        self.tmp.cleanup()

    def test_names_only(self):
        table = write(self.dir/"t.csv", [("2026-04-04","New York","Lisbon","flight",""),
                                         ("2026-04-07","Lisbon","Porto","drive",""),
                                         ("2026-04-08","Porto","Porto","stay",""),
                                         ("2026-04-09","OPO","London, United Kingdom","flight","")])
        rows, issues = reel.load_table(table, self.dir/"none")
        self.assertEqual(issues, [])
        self.assertEqual([r["mode"] for r in rows], ["flight","drive","stay","flight"])
        self.assertLess(rows[2]["km"], .01)
        self.assertAlmostEqual(rows[0]["km"], 5420, delta=20)

    def test_aliases_and_accents(self):
        p = Places()
        self.assertEqual(p.find("São Paulo")[:2], p.find("GRU")[:2])
        self.assertEqual(p.find("Paris, France")[:2], p.find("CDG")[:2])
        self.assertEqual(p.find("san jose, costa rica")[0], 9.9281)
        with self.assertRaisesRegex(ValueError, "Unknown place"):
            p.find("Nowhere Village")

    def test_own_places_win(self):
        mine = write(self.dir/"places.csv", [("Grandma's house","10.5","20.25")], ("name","lat","lon"))
        self.assertEqual(Places(mine).find("grandmas house")[:2], (10.5, 20.25))

    def test_auto_photos(self):
        folder = self.dir/"photos"
        folder.mkdir()
        photo(folder/"porto.jpg", "2026:04:08 12:00:00", (41.15, -8.62))
        photo(folder/"lisbon.jpg", "2026:04:05 09:00:00")
        photo(folder/"early.jpg", "2026:01:01 09:00:00")
        photo(folder/"plain.jpg")
        table = write(self.dir/"t.csv", [("2026-04-04","New York","Lisbon","flight",""),
                                         ("2026-04-07","Lisbon","Porto","drive","")])
        records = reel.read_records(table)
        reel.resolve(records)
        notes = reel_photos.assign(records, folder)
        self.assertEqual(records[0][1]["photos"], "lisbon.jpg")
        self.assertEqual(records[1][1]["photos"], "porto.jpg")
        self.assertTrue(any("early.jpg" in n and "before" in n for n in notes))
        self.assertTrue(any("plain.jpg" in n for n in notes))


class RenderTests(unittest.TestCase):
    def test_formats_and_themes(self):
        with tempfile.TemporaryDirectory() as tmp:
            world = Path(tmp)/"world.jpg"
            Image.new("RGB", (2048, 1024), (40, 90, 150)).save(world)
            rows, _ = reel.load_table(ROOT/"assets/itinerary.csv", Path("absent"))
            for aspect, theme in [("9:16","classic"), ("1:1","ocean"), ("16:9","mono")]:
                reel.apply_theme(theme)
                args = type("A", (), dict(width=360, format=aspect, map=world, unit="km",
                                          tag="Test", ending=None))()
                film = reel.Film(args, rows)
                for t in (.5, 4.5, film.duration-.5):
                    im = film.render(t)
                    self.assertEqual(im.size, reel.frame_size(360, aspect))
            reel.apply_theme("classic")
            self.assertEqual(reel.frame_size(1080, "4:5"), (1080, 1350))
            self.assertEqual(reel.frame_size(1080, "16:9"), (1920, 1080))


if __name__ == "__main__":
    unittest.main()
