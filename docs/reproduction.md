# Reproduction and validation

Use a separate checkout or copy for new experimental runs. Do not overwrite archived results. Retrieve raw bags with Git LFS; see [inventory](dataset_inventory.md).

Offline Python dependencies: create a virtual environment and install requirements.txt. The file is a dependency list, not a verified lockfile. ROS replay requires Ubuntu 22.04, ROS 2 Humble, rosbag2 SQLite support, SLAM Toolbox and Nav2 map server; use ROS system Python, not an unrelated Windows environment.

Run from the repository root. See [Run 05 instructions](../experiments/dec02_resolution/README.md) and [November 26 analysis](dec02_resolution_experiments.md). The November 26 runner has a historical baseline-map prerequisite and mixed replay rates; do not describe that run as rate matched. December 2 used 0.5x for all six reconstructions. Existing outputs must be moved aside in the separate checkout before rebuilding.

## Script status

- Current offline analysis: scripts/dual_slam_fusion_dec02.py and scripts/dual_slam_fusion_nov26.py; corrected analysis scripts under each experiment.
- Historical offline variants: dual_slam_fusion.py, dual_slam_fusion_v2.py, dual_slam_fusion_nov18.py, dual_slam_fusion_live_test.py. Their rasterization/export defects are corrected in current code; archived metrics and images remain historical and are not regenerated.
- Live preview: dual_slam_live_fusion_nov26.py and earlier live variant. Fixed alignment, configurable 15 s receipt-age and 10 s header-skew guards by default (not runtime-tested), not a joint estimator; no verified RF integration or navigation suitability.
- Empirical pixel-affine registration uses the original rotation center convention. Do not change it silently: a half-cell offset relative to cell-center geometry can change archived results. A physically calibrated transform requires new validation.

## Regression checks

Run python -m unittest discover -s tests -v with offline dependencies installed. Tests use synthetic grids and archived CSVs; they are not ROS hardware integration tests or ground-truth validation.

## Comparative interpretation

| Metric | Nov 26 | Dec 2 |
|---|---:|---:|
| Evaluation rectangle (m2) | 106.72 | 86.005 |
| Full-resolution union (m2) | 55.12 | 50.645 |
| Full-resolution B-only (m2) | 2.63 | 7.915 |
| Exact overlap conflict (%) | 3.4933 | 2.8398 |
| Union retained at A1440/B360 (%) | 96.20 | 92.84 |

The two runs have different paths, durations and rectangles. Greater complementary coverage is an observed difference, not a causal or statistically replicated result. Neither coverage nor sample count establishes mapping accuracy or actual RF savings.
