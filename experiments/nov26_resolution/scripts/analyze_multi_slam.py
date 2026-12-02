#!/usr/bin/env python3

import csv
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path.cwd()
EXPERIMENT = ROOT / "experiments/nov26_resolution"
MAPS = EXPERIMENT / "maps"
RESULTS = EXPERIMENT / "results" / "coverage"
RESULTS.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(ROOT / "scripts"))
import dual_slam_fusion_nov26 as fusion

RESOLUTIONS = (1440, 720, 360)
CELL_AREA = fusion.SCALE ** 2

def load_raster(robot, samples):
    map_path = MAPS / f"robot_{robot}_{samples}_final"

    if not map_path.with_suffix(".pgm").is_file():
        raise FileNotFoundError(f"Missing map: {map_path}.pgm")

    if not map_path.with_suffix(".yaml").is_file():
        raise FileNotFoundError(f"Missing metadata: {map_path}.yaml")

    relative_name = str(map_path.relative_to(ROOT))
    map_data = fusion.load_map(relative_name)

    if abs(map_data["resolution"] - fusion.SCALE) > 1e-5:
        raise ValueError(f"Unexpected map resolution: {map_path}")

    return fusion.rasterize(map_data)

def save_map_image(grid, destination):
    image = np.full(grid.shape, 205, dtype=np.uint8)
    image[grid == 0] = 254
    image[grid == 100] = 0

    if not cv2.imwrite(str(destination), image):
        raise RuntimeError(f"Could not save {destination}")

def main():
    print("Loading six reconstructed SLAM maps...", flush=True)

    robot_a = {
        samples: load_raster("a", samples)
        for samples in RESOLUTIONS
    }

    robot_b = {
        samples: load_raster("b", samples)
        for samples in RESOLUTIONS
    }

    print("Registering 1440-sample baseline maps...", flush=True)

    baseline_alignment = fusion.search(
        robot_a[1440],
        robot_b[1440]
    )

    if baseline_alignment["score"] <= -1e5:
        raise RuntimeError("Baseline map registration failed")

    print(
        f"Baseline alignment: "
        f"{baseline_alignment['angle']:.2f} degrees, "
        f"tx={baseline_alignment['tx']:.3f} m, "
        f"ty={baseline_alignment['ty']:.3f} m",
        flush=True
    )

    aligned_baseline_b = fusion.warp_grid(
        robot_b[1440],
        baseline_alignment["angle"],
        baseline_alignment["tx"],
        baseline_alignment["ty"]
    )

    # Define one fixed, provisional evaluation rectangle
    # from the baseline maps, shared by all comparisons.
    baseline_observed = (
        (robot_a[1440] >= 0) |
        (aligned_baseline_b >= 0)
    )

    observed_y, observed_x = np.where(baseline_observed)

    if len(observed_x) == 0:
        raise RuntimeError("No baseline observed cells")

    left = int(observed_x.min())
    right = int(observed_x.max()) + 1
    top = int(observed_y.min())
    bottom = int(observed_y.max()) + 1

    evaluation_region = np.zeros(
        (fusion.SIZE, fusion.SIZE), dtype=bool
    )
    evaluation_region[top:bottom, left:right] = True

    evaluation_cells = int(evaluation_region.sum())

    print(
        f"Fixed evaluation rectangle: {evaluation_cells} cells",
        flush=True
    )

    rows = []

    # Keep the same baseline rigid transform across
    # resolution combinations. This is a controlled
    # registration assumption, not proven per-run alignment.
    angle = baseline_alignment["angle"]
    tx = baseline_alignment["tx"]
    ty = baseline_alignment["ty"]

    for a_samples in RESOLUTIONS:
        for b_samples in RESOLUTIONS:
            experiment_name = f"a{a_samples}_b{b_samples}"

            a = robot_a[a_samples]
            b = fusion.warp_grid(
                robot_b[b_samples], angle, tx, ty
            )

            # Check registration quality for this resolution pair.
            occupied_a = a == 100
            distance_a = fusion.distance_transform_edt(~occupied_a)
            near_a = fusion.cv2.dilate(
                occupied_a.astype(np.uint8),
                np.ones((5, 5), np.uint8)
            ).astype(bool)

            alignment_score, proximity, conflict_ratio, registration_overlap = fusion.evaluate(
                a, b, distance_a, near_a
            )

            known_a = (a >= 0) & evaluation_region
            known_b = (b >= 0) & evaluation_region

            a_only = known_a & ~known_b
            b_only = known_b & ~known_a
            overlap = known_a & known_b
            combined = known_a | known_b
            unobserved = evaluation_region & ~combined

            conflict = (
                (((a == 100) & (b == 0)) |
                 ((a == 0) & (b == 100))) &
                evaluation_region
            )

            clean_a = fusion.clean_grid(a)
            clean_b = fusion.clean_grid(b)
            fused = fusion.fuse(clean_a, clean_b)

            fused_known = (fused >= 0) & evaluation_region

            def percentage(mask):
                return round(
                    100.0 * int(mask.sum()) / evaluation_cells,
                    4
                )

            row = {
                "registration_valid": alignment_score > -1e5,
                "registration_proximity": round(float(proximity), 4),
                "registration_conflict_ratio": round(float(conflict_ratio), 4),
                "registration_overlap_cells": int(registration_overlap),
                "a_samples": a_samples,
                "b_samples": b_samples,
                "a_coverage_pct": percentage(known_a),
                "b_coverage_pct": percentage(known_b),
                "combined_observed_pct": percentage(combined),
                "fused_known_pct": percentage(fused_known),
                "unobserved_pct": percentage(unobserved),
                "b_added_pct": percentage(b_only),
                "a_only_cells": int(a_only.sum()),
                "b_only_cells": int(b_only.sum()),
                "overlap_cells": int(overlap.sum()),
                "conflict_cells": int(conflict.sum()),
                "combined_area_m2": round(
                    int(combined.sum()) * CELL_AREA, 4
                ),
                "b_added_area_m2": round(
                    int(b_only.sum()) * CELL_AREA, 4
                ),
                "alignment_angle_deg": angle,
                "alignment_tx_m": tx,
                "alignment_ty_m": ty,
                "rf_transmission_time_s": "",
            }

            rows.append(row)

            save_map_image(
                fused,
                RESULTS / f"{experiment_name}_fused.png"
            )

            # Coverage contribution visualization:
            # gray=unobserved, red=A only,
            # blue=B only, green=both.
            figure = np.full(
                (fusion.SIZE, fusion.SIZE, 3),
                (140, 140, 140), dtype=np.uint8
            )
            figure[a_only] = (40, 40, 220)
            figure[b_only] = (220, 80, 40)
            figure[overlap] = (60, 180, 60)

            cv2.imwrite(
                str(RESULTS / f"{experiment_name}_coverage.png"),
                figure
            )

            print(
                f"{experiment_name}: "
                f"A={row['a_coverage_pct']:.2f}%, "
                f"B={row['b_coverage_pct']:.2f}%, "
                f"combined={row['combined_observed_pct']:.2f}%, "
                f"unobserved={row['unobserved_pct']:.2f}%",
                flush=True
            )

    output_csv = RESULTS / "multi_slam_resolution_results.csv"

    with open(output_csv, "w", newline="") as file:
        writer = csv.DictWriter(
            file, fieldnames=list(rows[0].keys())
        )
        writer.writeheader()
        writer.writerows(rows)

    print(f"\nRESULTS SAVED: {output_csv}", flush=True)
    print("Nine resolution combinations analyzed.", flush=True)
    print(
        "NOTE: Coverage uses a provisional rectangular "
        "evaluation region, not surveyed room area."
    )
    print(
        "NOTE: Alignment is held fixed from the "
        "1440/1440 baseline and requires validation "
        "for each reconstructed map."
    )
    print(
        "NOTE: Unobserved cells are not necessarily "
        "physically occluded."
    )

if __name__ == "__main__":
    main()
