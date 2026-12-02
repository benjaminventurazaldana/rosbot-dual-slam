from pathlib import Path
import csv
import numpy as np
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib.patches import Patch
import cv2

ROOT = Path("experiments/nov26_resolution")
SOURCE = ROOT / "results/coverage_corrected"
OUTPUT = ROOT / "results/paper_figures"
OUTPUT.mkdir(parents=True, exist_ok=True)

with open(
    SOURCE / "multi_slam_resolution_results.csv",
    newline=""
) as file:
    rows = list(csv.DictReader(file))

results = {
    (int(row["a_samples"]), int(row["b_samples"])): row
    for row in rows
}

samples = [1440, 720, 360]
labels = ["0.25°", "0.50°", "1.00°"]

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 10,
    "axes.labelsize": 10,
    "axes.titlesize": 11,
    "legend.fontsize": 9,
    "pdf.fonttype": 42,
    "ps.fonttype": 42,
    "axes.spines.top": False,
    "axes.spines.right": False
})

def save(fig, name):
    for extension in ("png", "pdf"):
        fig.savefig(
            OUTPUT / f"{name}.{extension}",
            dpi=300,
            bbox_inches="tight",
            facecolor="white"
        )
    plt.close(fig)
    print("SAVED:", name)


# FIGURE 1: Individual observed area from original maps

areas = {"a": [], "b": []}

for robot in ("a", "b"):
    for n in samples:
        image = cv2.imread(
            str(ROOT / "maps" /
                f"robot_{robot}_{n}_final.pgm"),
            cv2.IMREAD_GRAYSCALE
        )

        if image is None:
            raise RuntimeError("Missing original map")

        observed = np.count_nonzero(
            (image >= 250) | (image <= 100)
        )

        areas[robot].append(observed * 0.05**2)

fig, ax = plt.subplots(figsize=(5.5, 3.5))

x = np.arange(3)
width = 0.33

bars_a = ax.bar(
    x-width/2, areas["a"], width,
    label="Robot A"
)

bars_b = ax.bar(
    x+width/2, areas["b"], width,
    label="Robot B"
)

ax.bar_label(bars_a, fmt="%.2f", padding=3, fontsize=9)
ax.bar_label(bars_b, fmt="%.2f", padding=3, fontsize=9)

ax.set_xticks(x, labels)
ax.set_xlabel("Nominal LiDAR angular resolution")
ax.set_ylabel("Observed area (m²)")
ax.set_ylim(0, 65)
ax.legend()
ax.grid(axis="y", alpha=0.2)
ax.set_axisbelow(True)

save(fig, "fig01_individual_observed_area")


# FIGURE 2: Multi-SLAM coverage heatmap

coverage = np.array([
    [
        float(results[(a,b)]["combined_observed_pct"])
        for b in samples
    ]
    for a in samples
])

fig, ax = plt.subplots(figsize=(4.8, 3.8))

image = ax.imshow(
    coverage,
    cmap="Blues",
    vmin=0,
    vmax=60
)

for i in range(3):
    for j in range(3):
        ax.text(
            j, i, f"{coverage[i,j]:.2f}%",
            ha="center", va="center",
            color="white" if coverage[i,j] > 35 else "black",
            fontweight="bold"
        )

ax.set_xticks(range(3), labels)
ax.set_yticks(range(3), labels)
ax.set_xlabel("Robot B angular resolution")
ax.set_ylabel("Robot A angular resolution")

fig.colorbar(
    image, ax=ax,
    label="Combined observed coverage (%)"
)

save(fig, "fig02_multi_slam_coverage")


# FIGURE 3: Additional area contributed by Robot B

additional = np.array([
    [
        float(results[(a,b)]["b_added_area_m2"])
        for b in samples
    ]
    for a in samples
])

fig, ax = plt.subplots(figsize=(5.8, 3.7))

x = np.arange(3)
width = 0.24

for j, b in enumerate(samples):
    bars = ax.bar(
        x + (j-1)*width,
        additional[:,j],
        width,
        label=f"B: {labels[j]}"
    )

    ax.bar_label(
        bars, fmt="%.2f",
        padding=3, fontsize=8
    )

ax.set_xticks(x, labels)
ax.set_xlabel("Robot A angular resolution")
ax.set_ylabel("Additional observed area (m²)")
ax.set_ylim(0, 12)
ax.legend()
ax.grid(axis="y", alpha=0.2)
ax.set_axisbelow(True)

save(fig, "fig03_follower_contribution")


# FIGURE 4: Follower sample reduction versus retained coverage

reductions = np.array([0, 50, 75])

baseline = float(
    results[(1440,1440)]["combined_observed_pct"]
)

retention = [
    100 * float(
        results[(1440,b)]["combined_observed_pct"]
    ) / baseline
    for b in samples
]

fig, ax = plt.subplots(figsize=(5.5, 3.4))

ax.plot(
    reductions,
    retention,
    marker="o",
    linewidth=2,
    label="Leader fixed at 1440 samples"
)

for x_value, y_value in zip(reductions, retention):
    ax.annotate(
        f"{y_value:.2f}%",
        (x_value, y_value),
        xytext=(0, 9),
        textcoords="offset points",
        ha="center"
    )

ax.set_xticks(reductions)
ax.set_xlabel("Follower LiDAR sample reduction (%)")
ax.set_ylabel("Baseline coverage retained (%)")
ax.set_ylim(0, 110)
ax.set_xlim(-5, 85)
ax.grid(alpha=0.2)
ax.legend(loc="lower left")

save(fig, "fig04_follower_coverage_tradeoff")


# FIGURE 5: Spatial coverage comparison

fig, axes = plt.subplots(
    1, 3, figsize=(10.5, 4.0)
)

for ax, b, label in zip(axes, samples, labels):

    image = cv2.imread(
        str(SOURCE / f"a1440_b{b}_coverage.png")
    )

    if image is None:
        raise RuntimeError("Missing coverage image")

    image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)

    ax.imshow(image)

    coverage_value = float(
        results[(1440,b)]["combined_observed_pct"]
    )

    ax.set_title(
        f"B: {label}\nCoverage: {coverage_value:.2f}%"
    )

    # Source images were enlarged 3x.
    # 1 meter = 20 original cells = 60 image pixels.

    height, width = image.shape[:2]

    ax.plot(
        [20, 80],
        [height-22, height-22],
        color="black",
        linewidth=3
    )

    ax.text(
        50, height-30, "1 m",
        ha="center", fontsize=8,
        bbox=dict(facecolor="white", edgecolor="none",
                  pad=1)
    )

    ax.axis("off")

legend = [
    Patch(facecolor=np.array([220,60,60])/255,
          label="Robot A only"),
    Patch(facecolor=np.array([50,100,220])/255,
          label="Robot B only"),
    Patch(facecolor=np.array([70,170,70])/255,
          label="Both robots"),
    Patch(facecolor=np.array([205,205,205])/255,
          label="Unobserved")
]

fig.legend(
    handles=legend,
    loc="lower center",
    ncol=4,
    frameon=False
)

fig.suptitle(
    "Spatial coverage with full-resolution leader",
    fontsize=12
)

fig.subplots_adjust(bottom=0.15)

save(fig, "fig05_spatial_coverage_comparison")

print("\nALL FIVE FIGURES GENERATED")
print("Output directory:", OUTPUT)
