from pathlib import Path
from PIL import Image
import numpy as np
import csv

results_folder = Path(__file__).resolve().parent.parent / "results"
source_folder = results_folder / "coverage_corrected"
output_file = source_folder / "verified_resolution_metrics.csv"

resolutions = [1440, 720, 360]
cell_area = 0.05 ** 2
pixels_per_cell = 9

def load_map(filename):
    image = np.array(Image.open(source_folder / filename).convert("L"))
    assert image.shape == (501, 618)
    assert np.isin(image, [0, 205, 254]).all()

    grid = image[::3, ::3]
    assert np.array_equal(
        image,
        np.repeat(np.repeat(grid, 3, axis=0), 3, axis=1)
    )
    return grid

results = []
baseline_combined = None

for a_samples in resolutions:
    for b_samples in resolutions:

        map_a = load_map(f"a{a_samples}_aligned.png")
        map_b = load_map(f"b{b_samples}_aligned.png")
        fused = load_map(f"a{a_samples}_b{b_samples}_fused.png")

        known_a = map_a != 205
        known_b = map_b != 205

        only_a = known_a & ~known_b
        only_b = known_b & ~known_a
        combined = known_a | known_b
        overlap = known_a & known_b
        conflicts = overlap & (map_a != map_b)
        agreement = overlap & ~conflicts

        total = map_a.size
        combined_count = np.count_nonzero(combined)
        conflict_count = np.count_nonzero(conflicts)
        fused_count = np.count_nonzero(fused != 205)

        expected_fused = np.full_like(map_a, 205)
        expected_fused[only_a] = map_a[only_a]
        expected_fused[only_b] = map_b[only_b]
        expected_fused[agreement] = map_a[agreement]

        assert np.array_equal(fused, expected_fused)
        assert fused_count == combined_count - conflict_count

        # Independently verify the color-coded coverage map.
        expected_coverage = np.full((*map_a.shape, 3), 205, dtype=np.uint8)
        expected_coverage[only_a] = (220, 60, 60)
        expected_coverage[only_b] = (50, 100, 220)
        expected_coverage[overlap] = (70, 170, 70)

        coverage_image = np.array(
            Image.open(
                source_folder / f"a{a_samples}_b{b_samples}_coverage.png"
            ).convert("RGB")
        )

        expected_coverage = np.repeat(
            np.repeat(expected_coverage, 3, axis=0), 3, axis=1
        )

        assert np.array_equal(coverage_image, expected_coverage)

        if baseline_combined is None:
            baseline_combined = combined_count

        result = {
            "a_samples": a_samples,
            "b_samples": b_samples,
            "a_angular_resolution_deg": 360 / a_samples,
            "b_angular_resolution_deg": 360 / b_samples,
            "evaluation_cells": total,
            "evaluation_area_m2": round(total * cell_area, 4),
            "a_observed_cells": np.count_nonzero(known_a),
            "b_observed_cells": np.count_nonzero(known_b),
            "a_coverage_pct": round(100 * np.count_nonzero(known_a) / total, 4),
            "b_coverage_pct": round(100 * np.count_nonzero(known_b) / total, 4),
            "combined_observed_cells": combined_count,
            "combined_observed_pct": round(100 * combined_count / total, 4),
            "combined_area_m2": round(combined_count * cell_area, 4),
            "fused_known_cells": fused_count,
            "fused_known_pct": round(100 * fused_count / total, 4),
            "fused_area_m2": round(fused_count * cell_area, 4),
            "a_only_cells": np.count_nonzero(only_a),
            "b_only_cells": np.count_nonzero(only_b),
            "overlap_cells": np.count_nonzero(overlap),
            "unobserved_cells": total - combined_count,
            "unobserved_pct": round(100 * (total - combined_count) / total, 4),
            "b_added_pct": round(100 * np.count_nonzero(only_b) / total, 4),
            "b_added_area_m2": round(np.count_nonzero(only_b) * cell_area, 4),
            "conflict_cells": conflict_count,
            "conflict_ratio_pct": round(
                100 * conflict_count / np.count_nonzero(overlap), 4
            ),
            "coverage_retention_pct": round(
                100 * combined_count / baseline_combined, 4
            ),
            "fusion_verification": "PASS",
            "coverage_verification": "PASS"
        }

        results.append(result)

        print(f"A: {a_samples} | B: {b_samples}")
        print(f"  Combined coverage: {result['combined_observed_pct']}%")
        print(f"  Fused coverage: {result['fused_known_pct']}%")
        print(f"  Fused area: {result['fused_area_m2']} m2")
        print(f"  Coverage retention: {result['coverage_retention_pct']}%")
        print("  Fusion verification: PASS")
        print("  Coverage verification: PASS")
        print()

with output_file.open("w", newline="", encoding="utf-8") as csv_file:
    writer = csv.DictWriter(csv_file, fieldnames=results[0].keys())
    writer.writeheader()
    writer.writerows(results)

print("All nine configurations passed.")
print(f"Verified metrics saved to: {output_file}")
