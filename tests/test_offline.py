import csv
import importlib.util
from pathlib import Path
import tempfile
import unittest

import cv2
import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[1]

def load_module(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

class OfflineTests(unittest.TestCase):
    def test_raster_and_export(self):
        for name in ("dual_slam_fusion", "dual_slam_fusion_v2", "dual_slam_fusion_nov18", "dual_slam_fusion_live_test", "dual_slam_fusion_nov26", "dual_slam_fusion_dec02"):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as directory:
                module = load_module(name)
                module.HOME = directory
                if hasattr(module, "PREFIX"):
                    module.PREFIX = "test"
                grid = np.array([[0, 100, -1], [100, 0, 0]], dtype=np.int16)
                raster = module.rasterize({"grid": grid, "origin": (0.0, 0.0), "yaw": 0.0, "resolution": module.SCALE})
                self.assertEqual(np.count_nonzero(raster >= 0), 5)
                self.assertEqual(np.count_nonzero(raster == 100), 2)
                np.testing.assert_array_equal(module.warp_grid(raster, 0, 0, 0), raster)
                path = Path(module.save_ros_map(raster))
                image = cv2.imread(str(path.with_suffix(".pgm")), 0)
                self.assertEqual(image.shape, raster.shape)
                np.testing.assert_array_equal(image[raster == 100], 0)
                np.testing.assert_array_equal(image[raster == 0], 254)
                np.testing.assert_array_equal(image[raster == -1], 205)
                metadata = yaml.safe_load(path.with_suffix(".yaml").read_text())
                self.assertEqual(metadata["image"], path.name + ".pgm")
                loaded = module.load_map(path.name)
                np.testing.assert_array_equal(module.rasterize(loaded), raster)

    def test_conflicts(self):
        module = load_module("dual_slam_fusion_dec02")
        a = np.array([[0, 100, -1, 0, -1]], dtype=np.int16)
        b = np.array([[100, 100, 0, -1, -1]], dtype=np.int16)
        np.testing.assert_array_equal(module.fuse(a, b), [[-1, 100, 0, 0, -1]])

    def test_archived_csvs(self):
        for experiment, total in (("nov26_resolution", 42688), ("dec02_resolution", 34402)):
            path = ROOT / "experiments" / experiment / "results/coverage_corrected/multi_slam_resolution_results.csv"
            with path.open(newline="") as file:
                rows = list(csv.DictReader(file))
            self.assertEqual(len(rows), 9)
            self.assertEqual({(int(r["a_samples"]), int(r["b_samples"])) for r in rows}, {(a,b) for a in (1440,720,360) for b in (1440,720,360)})
            for row in rows:
                a, b, overlap, conflict = (int(row[k]) for k in ("a_only_cells","b_only_cells","overlap_cells","conflict_cells"))
                union = a+b+overlap
                self.assertLessEqual(conflict, overlap)
                self.assertLessEqual(union, total)
                self.assertAlmostEqual(float(row["combined_area_m2"]), union*0.0025, places=4)
                self.assertAlmostEqual(float(row["b_added_area_m2"]), b*0.0025, places=4)
                self.assertAlmostEqual(float(row["combined_observed_pct"]), 100*union/total, places=3)
                self.assertAlmostEqual(float(row["fused_known_pct"]), 100*(union-conflict)/total, places=3)
                self.assertAlmostEqual(float(row["exact_overlap_conflict_pct"]), 100*conflict/overlap, places=3)
                self.assertEqual(row["rf_transmission_time_s"], "")

if __name__ == "__main__":
    unittest.main()
