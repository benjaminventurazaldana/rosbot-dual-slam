from pathlib import Path
from PIL import Image
import numpy as np

maps_directory = Path("experiments/dec02_resolution/maps")

for robot in ["robot_a", "robot_b"]:
    for samples in [1440, 720, 360]:

        map_name = f"{robot}_{samples}_final"
        pgm_path = maps_directory / f"{map_name}.pgm"
        yaml_path = maps_directory / f"{map_name}.yaml"

        print("\n" + "=" * 60)
        print(map_name)

        with Image.open(pgm_path) as image:
            grid = np.array(image.convert("L"))
            width, height = image.size

        values, counts = np.unique(grid, return_counts=True)

        print(f"Dimensions: {width} x {height}")
        print(f"Total cells: {grid.size:,}")

        print("Pixel values and cell counts:")
        for value, count in zip(values, counts):
            print(f"  Value {value}: {count:,} cells")

        print("\nMap metadata:")
        print(yaml_path.read_text())

print("\nALL SIX ORIGINAL MAPS INSPECTED")
