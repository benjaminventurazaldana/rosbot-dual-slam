from pathlib import Path
import json
import itertools
import math
import cv2
import yaml
import numpy as np
from PIL import Image

root = Path("experiments/dec02_resolution")
output = root / "results/coverage_corrected"

resolution = 0.05
canvas_size = 480
center = canvas_size // 2
sample_counts = (1440, 720, 360)

registration = json.loads(
    (root / "results/registration/registration_transforms.json").read_text()
)

def transformation_matrix(name):
    parameters = registration[name]
    angle = math.radians(parameters["angle"])
    cosine = math.cos(angle)
    sine = math.sin(angle)
    tx = parameters["tx"]
    ty = parameters["ty"]

    affine = np.array([
        [cosine, sine,
         center * (1 - cosine - sine) + tx / resolution],
        [-sine, cosine,
         center * (1 + sine - cosine) - ty / resolution]
    ], dtype=np.float32)

    return np.vstack([affine, [0, 0, 1]])

baseline = transformation_matrix("B1440_to_A1440")

transforms = {
    ("a", 1440): np.eye(3),
    ("a", 720): transformation_matrix("A720_to_A1440"),
    ("a", 360): transformation_matrix("A360_to_A1440"),
    ("b", 1440): baseline,
    ("b", 720): baseline @ transformation_matrix("B720_to_B1440"),
    ("b", 360): baseline @ transformation_matrix("B360_to_B1440")
}

aligned_maps = {}

print("\n=== STEP 1: RECONSTRUCT ORIGINAL MAP ALIGNMENT ===")

for robot in ("a", "b"):
    for samples in sample_counts:
        key = (robot, samples)
        name = f"robot_{robot}_{samples}_final"

        image = np.array(
            Image.open(root / "maps" / f"{name}.pgm").convert("L")
        )

        metadata = yaml.safe_load(
            (root / "maps" / f"{name}.yaml").read_text()
        )

        image = np.flipud(image)

        grid = np.full(image.shape, -1, dtype=np.int16)
        grid[image >= 250] = 0
        grid[image <= 100] = 100

        known = grid >= 0
        rows, columns = np.indices(grid.shape)

        x = (columns[known] + 0.5) * metadata["resolution"]
        y = (rows[known] + 0.5) * metadata["resolution"]

        origin_x, origin_y, yaw = metadata["origin"]

        world_x = origin_x + math.cos(yaw)*x - math.sin(yaw)*y
        world_y = origin_y + math.sin(yaw)*x + math.cos(yaw)*y

        pixel_x = np.floor(
            world_x / resolution + center + 1e-9
        ).astype(int)

        pixel_y = canvas_size - 1 - np.floor(
            world_y / resolution + center + 1e-9
        ).astype(int)

        valid = (
            (pixel_x >= 0) & (pixel_x < canvas_size) &
            (pixel_y >= 0) & (pixel_y < canvas_size)
        )

        raster = np.full(
            (canvas_size, canvas_size), -1, dtype=np.int16
        )

        values = grid[known][valid]
        pixel_x = pixel_x[valid]
        pixel_y = pixel_y[valid]

        raster[pixel_y[values == 0], pixel_x[values == 0]] = 0
        raster[pixel_y[values == 100], pixel_x[values == 100]] = 100

        assert np.count_nonzero(raster >= 0) == np.count_nonzero(known)

        aligned = cv2.warpAffine(
            raster,
            transforms[key][:2],
            (canvas_size, canvas_size),
            flags=cv2.INTER_NEAREST,
            borderMode=cv2.BORDER_CONSTANT,
            borderValue=-1
        )

        aligned_maps[key] = aligned

        print(
            f"{robot.upper()}{samples}: "
            f"original={np.count_nonzero(known):,}, "
            f"aligned={np.count_nonzero(aligned >= 0):,}"
        )

print("\n=== STEP 2: RECONSTRUCT EVALUATION REGION ===")

all_observed = np.logical_or.reduce(
    [grid >= 0 for grid in aligned_maps.values()]
)

rows, columns = np.nonzero(all_observed)

ymin, ymax = rows.min(), rows.max() + 1
xmin, xmax = columns.min(), columns.max() + 1

aligned_maps = {
    key: grid[ymin:ymax, xmin:xmax]
    for key, grid in aligned_maps.items()
}

width = xmax - xmin
height = ymax - ymin
total_cells = width * height

print(f"Dimensions: {width} x {height}")
print(f"Total cells: {total_cells:,}")
print(f"Total area: {total_cells * resolution**2:.3f} m2")
print(f"Raster bounds: {xmin},{ymin},{xmax},{ymax}")

def occupancy_image(grid):
    image = np.full(grid.shape, 205, dtype=np.uint8)
    image[grid == 0] = 254
    image[grid == 100] = 0
    return image

def enlarge(image):
    return np.repeat(np.repeat(image, 3, axis=0), 3, axis=1)

verification_results = []

def compare_image(name, expected, mode):
    actual = np.array(
        Image.open(output / name).convert(mode)
    )

    if actual.shape != expected.shape:
        print(f"FAIL: {name} - dimensions differ")
        verification_results.append(False)
        return

    difference = actual != expected

    if difference.ndim == 3:
        difference = np.any(difference, axis=2)

    mismatched_pixels = np.count_nonzero(difference)
    passed = mismatched_pixels == 0

    verification_results.append(passed)

    print(
        f"{'PASS' if passed else 'FAIL'}: {name} | "
        f"mismatched pixels={mismatched_pixels:,}"
    )

print("\n=== STEP 3: VERIFY SIX ALIGNED MAPS ===")

for (robot, samples), grid in aligned_maps.items():
    compare_image(
        f"{robot}{samples}_aligned.png",
        enlarge(occupancy_image(grid)),
        "L"
    )

print("\n=== STEP 4: VERIFY NINE FUSED MAPS AND COVERAGE IMAGES ===")

for a_samples, b_samples in itertools.product(sample_counts, repeat=2):

    a = aligned_maps[("a", a_samples)]
    b = aligned_maps[("b", b_samples)]

    known_a = a >= 0
    known_b = b >= 0

    only_a = known_a & ~known_b
    only_b = known_b & ~known_a
    overlap = known_a & known_b
    union = known_a | known_b
    conflicts = overlap & (a != b)

    fused = np.full(a.shape, -1, dtype=np.int16)

    fused[only_a] = a[only_a]
    fused[only_b] = b[only_b]

    agreement = overlap & (a == b)
    fused[agreement] = a[agreement]

    prefix = f"a{a_samples}_b{b_samples}"

    compare_image(
        f"{prefix}_fused.png",
        enlarge(occupancy_image(fused)),
        "L"
    )

    coverage = np.full(
        (*a.shape, 3), 205, dtype=np.uint8
    )

    coverage[only_a] = (220, 60, 60)
    coverage[only_b] = (50, 100, 220)
    coverage[overlap] = (70, 170, 70)

    compare_image(
        f"{prefix}_coverage.png",
        enlarge(coverage),
        "RGB"
    )

    print(
        f"  A={100*np.count_nonzero(known_a)/total_cells:.4f}% | "
        f"B={100*np.count_nonzero(known_b)/total_cells:.4f}% | "
        f"Combined={100*np.count_nonzero(union)/total_cells:.4f}% | "
        f"Fused={100*np.count_nonzero(fused >= 0)/total_cells:.4f}% | "
        f"Conflicts={np.count_nonzero(conflicts)}"
    )

print("\n=== FINAL VERIFICATION SUMMARY ===")
print(f"Images checked: {len(verification_results)}")
print(f"Passed: {sum(verification_results)}")
print(f"Failed: {len(verification_results)-sum(verification_results)}")

if all(verification_results):
    print("PASS: ALL EXPORTED IMAGES EXACTLY REPRODUCED")
else:
    print("FAIL: DIFFERENCES REQUIRE INVESTIGATION")

print("No experimental files modified.")

raise SystemExit(0 if len(verification_results) == 24 and all(verification_results) else 1)
