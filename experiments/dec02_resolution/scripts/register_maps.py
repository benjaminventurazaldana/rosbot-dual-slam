import sys
import json
import cv2
import numpy as np
from pathlib import Path
from scipy.ndimage import distance_transform_edt

sys.path.insert(0, "scripts")
import dual_slam_fusion_dec02 as fusion

ROOT = Path("experiments/dec02_resolution")
OUTPUT = ROOT / "results/registration"
OUTPUT.mkdir(parents=True, exist_ok=True)

maps = {}

for robot in ("a", "b"):
    for samples in (1440, 720, 360):
        name = str(ROOT / "maps" / f"robot_{robot}_{samples}_final")
        maps[(robot, samples)] = fusion.rasterize(
            fusion.load_map(name)
        )

comparisons = [
    ("A720_to_A1440", ("a", 1440), ("a", 720), (0, 0)),
    ("A360_to_A1440", ("a", 1440), ("a", 360), (0, 0)),
    ("B720_to_B1440", ("b", 1440), ("b", 720), (0, 0)),
    ("B360_to_B1440", ("b", 1440), ("b", 360), (0, 0)),
    ("B1440_to_A1440", ("a", 1440), ("b", 1440), (0, 4.3434)),
]

results = {}

for name, reference, moving, initial in comparisons:
    print(f"\nRegistering {name}", flush=True)

    fusion.INITIAL_ANGLE = 0.0
    fusion.INITIAL_TRANSLATION = initial

    a = maps[reference]
    occupied_a = a == 100
    dist_a = distance_transform_edt(~occupied_a)

    near_a = cv2.dilate(
        occupied_a.astype(np.uint8),
        np.ones((5, 5), np.uint8)
    ).astype(bool)

    def test(angle, dx, dy):
        tx = initial[0] + dx
        ty = initial[1] + dy

        warped = fusion.warp_grid(
            maps[moving], angle, tx, ty
        )

        score, proximity, conflict, overlap = fusion.evaluate(
            a, warped, dist_a, near_a
        )

        score -= 0.0005 * abs(angle)
        score -= 0.005 * np.hypot(dx, dy)

        return {
            "angle": float(angle),
            "tx": float(tx),
            "ty": float(ty),
            "score": float(score),
            "proximity": float(proximity),
            "conflict": float(conflict),
            "overlap": int(overlap)
        }

    best = max(
        (
            test(angle, dx, dy)
            for angle in range(-15, 16, 5)
            for dx in np.arange(-0.5, 0.51, 0.1)
            for dy in np.arange(-0.5, 0.51, 0.1)
        ),
        key=lambda result: result["score"]
    )

    for angle_step, distance_step in [(1.0, 0.05), (0.5, 0.025)]:
        center = best.copy()

        best = max(
            (
                test(
                    center["angle"] + da,
                    center["tx"] - initial[0] + dx,
                    center["ty"] - initial[1] + dy
                )
                for da in np.arange(-2, 2.01, angle_step)
                for dx in np.arange(-0.1, 0.101, distance_step)
                for dy in np.arange(-0.1, 0.101, distance_step)
            ),
            key=lambda result: result["score"]
        )

    if best["score"] <= -1e5:
        raise RuntimeError(f"No usable registration: {name}")

    results[name] = best
    print(best, flush=True)

output_file = OUTPUT / "registration_transforms.json"

output_file.write_text(
    json.dumps(results, indent=4),
    encoding="utf-8"
)

print("\nALL FIVE REGISTRATIONS COMPLETE")
print("Saved:", output_file)
