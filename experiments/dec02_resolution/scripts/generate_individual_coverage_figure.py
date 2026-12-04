from pathlib import Path
from PIL import Image
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

results_folder = Path(__file__).resolve().parent.parent / "results"
source_folder = results_folder / "coverage_corrected"
output_folder = results_folder / "paper_figures"

output_folder.mkdir(parents=True, exist_ok=True)

plt.rcParams.update({
    "font.family": "serif",
    "font.size": 9,
    "pdf.fonttype": 42
})

figure, axes = plt.subplots(1, 2, figsize=(7.16, 3.7))

maps = [
    ("a1440_aligned.png", "(a) Robot A"),
    ("b1440_aligned.png", "(b) Robot B")
]

for axis, (filename, label) in zip(axes, maps):

    image = np.array(
        Image.open(source_folder / filename).convert("L")
    )

    observed = np.count_nonzero(
        (image == 0) | (image == 254)
    )

    coverage = 100 * observed / image.size

    axis.imshow(
        image,
        cmap="gray",
        vmin=0,
        vmax=255,
        interpolation="nearest",
        extent=[0, 10.30, 0, 8.35]
    )

    axis.set_title(
        f"{label}\n"
        r"1440 samples/rev ($0.25^\circ$)"
        f"\nCoverage: {coverage:.2f}%",
        fontsize=9,
        pad=8
    )

    axis.set_xticks([])
    axis.set_yticks([])

    axis.plot(
        [0.35, 1.35],
        [0.35, 0.35],
        color="black",
        linewidth=2
    )

    axis.text(
        0.85, 0.55, "1 m",
        ha="center",
        fontsize=8,
        color="black"
    )

legend_items = [
    Patch(facecolor="#fefefe", edgecolor="black", label="Free"),
    Patch(facecolor="#000000", edgecolor="black", label="Occupied"),
    Patch(facecolor="#cdcdcd", edgecolor="black", label="Unknown")
]

figure.legend(
    handles=legend_items,
    loc="lower center",
    ncol=3,
    frameon=False,
    bbox_to_anchor=(0.5, 0.01)
)

figure.subplots_adjust(
    left=0.02,
    right=0.98,
    top=0.80,
    bottom=0.12,
    wspace=0.06
)

pdf_path = output_folder / "fig06_individual_coverage_comparison.pdf"
png_path = output_folder / "fig06_individual_coverage_comparison.png"

figure.savefig(pdf_path, bbox_inches="tight")
figure.savefig(png_path, dpi=600, bbox_inches="tight")

plt.close(figure)

print("Figure successfully generated:")
print(pdf_path.resolve())
print(png_path.resolve())
