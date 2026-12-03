from pathlib import Path
import importlib.util
import itertools
import json
import csv
import cv2
import numpy as np

ROOT = Path("experiments/dec02_resolution")
OUTPUT = ROOT / "results/coverage_corrected"
OUTPUT.mkdir(parents=True, exist_ok=True)

spec = importlib.util.spec_from_file_location(
    "fusion", "scripts/dual_slam_fusion_dec02.py"
)
fusion = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fusion)

RESOLUTIONS = (1440, 720, 360)
CELL_AREA = fusion.SCALE ** 2

def matrix(angle, tx, ty):
    affine = fusion.transform_matrix(angle, tx, ty)
    return np.vstack([affine, [0, 0, 1]])

identity = np.eye(3)

registration = json.loads(
    (ROOT / "results/registration/registration_transforms.json").read_text(
        encoding="utf-8"
    )
)

def registered_matrix(name):
    result = registration[name]
    return matrix(result["angle"], result["tx"], result["ty"])

baseline = registered_matrix("B1440_to_A1440")

transforms = {
    ("a", 1440): identity,
    ("a", 720): registered_matrix("A720_to_A1440"),
    ("a", 360): registered_matrix("A360_to_A1440"),
    ("b", 1440): baseline,
    ("b", 720): baseline @ registered_matrix("B720_to_B1440"),
    ("b", 360): baseline @ registered_matrix("B360_to_B1440"),
}

maps = {}
raw_counts = {}

print("=== ALIGNING ALL SIX MAPS ===")

for robot in ("a", "b"):
    for samples in RESOLUTIONS:
        key = (robot, samples)

        name = str(
            ROOT / "maps" /
            f"robot_{robot}_{samples}_final"
        )

        data = fusion.load_map(name)
        raw = fusion.rasterize(data)

        raw_counts[key] = int(
            np.count_nonzero(data["grid"] >= 0)
        )

        raster_count = np.count_nonzero(raw >= 0)

        if raster_count != raw_counts[key]:
            raise RuntimeError(
                f"Rasterization count mismatch: {key}"
            )

        aligned = cv2.warpAffine(
            raw,
            transforms[key][:2],
            (fusion.SIZE, fusion.SIZE),
            flags=cv2.INTER_NEAREST,
            borderMode=cv2.BORDER_CONSTANT,
            borderValue=-1
        )

        maps[key] = aligned

        aligned_count = np.count_nonzero(aligned >= 0)

        print(
            f"{robot.upper()}{samples}: "
            f"original={raw_counts[key]}, "
            f"aligned={aligned_count}"
        )

# Fixed evaluation rectangle encompassing all six maps.
# This is an experimental region, not surveyed floor area.

all_observed = np.logical_or.reduce(
    [grid >= 0 for grid in maps.values()]
)

rows, cols = np.nonzero(all_observed)

ymin, ymax = rows.min(), rows.max() + 1
xmin, xmax = cols.min(), cols.max() + 1

maps = {
    key: grid[ymin:ymax, xmin:xmax]
    for key, grid in maps.items()
}

height = ymax - ymin
width = xmax - xmin
total = width * height

print("\n=== COMMON EVALUATION REGION ===")
print("Dimensions:", width, "x", height)
print("Total cells:", total)
print("Total area (m2):", total * CELL_AREA)

(OUTPUT / "evaluation_region.txt").write_text(
    f"Width: {width}\n"
    f"Height: {height}\n"
    f"Cells: {total}\n"
    f"Area_m2: {total * CELL_AREA}\n"
    f"Raster_bounds: {xmin},{ymin},{xmax},{ymax}\n",
    encoding="utf-8"
)

def count(mask):
    return int(np.count_nonzero(mask))

def pct(cells):
    return round(100 * cells / total, 4)

def save_map(path, grid):
    image = np.full(grid.shape, 205, dtype=np.uint8)
    image[grid == 0] = 254
    image[grid == 100] = 0

    cv2.imwrite(
        str(path),
        cv2.resize(
            image, None, fx=3, fy=3,
            interpolation=cv2.INTER_NEAREST
        )
    )

for (robot, samples), grid in maps.items():
    save_map(
        OUTPUT / f"{robot}{samples}_aligned.png",
        grid
    )

results = []

print("\n=== NINE CORRECTED COMPARISONS ===")

for a_samples, b_samples in itertools.product(
    RESOLUTIONS, repeat=2
):
    a = maps[("a", a_samples)]
    b = maps[("b", b_samples)]

    known_a = a >= 0
    known_b = b >= 0

    only_a = known_a & ~known_b
    only_b = known_b & ~known_a

    overlap = known_a & known_b
    union = known_a | known_b
    unknown = ~union

    conflicts = overlap & (a != b)

    # Conservative fusion without morphological cleanup.
    fused = np.full(a.shape, -1, dtype=np.int16)
    fused[only_a] = a[only_a]
    fused[only_b] = b[only_b]
    fused[overlap & (a == b)] = a[overlap & (a == b)]

    a_count = count(known_a)
    b_count = count(known_b)
    union_count = count(union)
    overlap_count = count(overlap)
    conflict_count = count(conflicts)

    assert union_count == (
        a_count + b_count - overlap_count
    )

    assert count(fused >= 0) == (
        union_count - conflict_count
    )

    row = {
        "a_samples": a_samples,
        "b_samples": b_samples,
        "a_coverage_pct": pct(a_count),
        "b_coverage_pct": pct(b_count),
        "combined_observed_pct": pct(union_count),
        "fused_known_pct": pct(count(fused >= 0)),
        "unobserved_pct": pct(count(unknown)),
        "b_added_pct": pct(count(only_b)),
        "a_only_cells": count(only_a),
        "b_only_cells": count(only_b),
        "overlap_cells": overlap_count,
        "conflict_cells": conflict_count,
        "exact_overlap_conflict_pct": round(
            100 * conflict_count / max(overlap_count, 1),
            4
        ),
        "combined_area_m2": round(
            union_count * CELL_AREA, 4
        ),
        "b_added_area_m2": round(
            count(only_b) * CELL_AREA, 4
        ),
        "rf_transmission_time_s": ""
    }

    results.append(row)

    prefix = f"a{a_samples}_b{b_samples}"

    # BGR colors used by OpenCV:
    # Gray = unobserved, red = A only,
    # blue = B only, green = overlap.

    coverage = np.full(
        (*a.shape, 3), 205, dtype=np.uint8
    )

    coverage[only_a] = (60, 60, 220)
    coverage[only_b] = (220, 100, 50)
    coverage[overlap] = (70, 170, 70)

    coverage = cv2.resize(
        coverage, None, fx=3, fy=3,
        interpolation=cv2.INTER_NEAREST
    )

    cv2.imwrite(
        str(OUTPUT / f"{prefix}_coverage.png"),
        coverage
    )

    save_map(
        OUTPUT / f"{prefix}_fused.png",
        fused
    )

    print(
        f"A{a_samples}/B{b_samples} | "
        f"A={row['a_coverage_pct']:.2f}% | "
        f"B={row['b_coverage_pct']:.2f}% | "
        f"Combined={row['combined_observed_pct']:.2f}% | "
        f"Fused={row['fused_known_pct']:.2f}% | "
        f"Conflict={row['exact_overlap_conflict_pct']:.2f}%"
    )

csv_path = OUTPUT / "multi_slam_resolution_results.csv"

with csv_path.open(
    "w", newline="", encoding="utf-8"
) as file:
    writer = csv.DictWriter(
        file, fieldnames=list(results[0].keys())
    )
    writer.writeheader()
    writer.writerows(results)

print("\nALL NINE CORRECTED COMPARISONS COMPLETE")
print("Results:", csv_path)
