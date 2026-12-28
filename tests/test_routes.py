"""Offline tests. Run python -m unittest discover -s tests."""
import csv
import sys
import tempfile
import unittest
from pathlib import Path
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import reel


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


if __name__ == "__main__":
    unittest.main()
