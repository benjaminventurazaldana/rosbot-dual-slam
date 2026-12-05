# Cooperative Multi-Robot Mapping — Dual SLAM

**University of Texas at Arlington (UTA) · TWIST Lab · Dr. Debashri Roy**

**Research title:** Cooperative Multi-Robot Mapping: A Dual-SLAM Approach via Wireless Edge Computing

**Last updated:** December 4, 2026

**December 2, 2026 correction:** The current offline registration results below incorporate the corrected unknown-cell classification. Earlier committed images and diagnostics remain historical; see [December 2 research progress](docs/dec02_resolution_experiments.md).

## Current status

**Latest physical recording: December 2 Run 05.** All six reconstructions and nine comparisons are archived in [the December 2 experiment](experiments/dec02_resolution/README.md). The November 26 dataset results immediately below are a separate earlier experiment, not the December 2 Run 05 results.

**November 26 dataset — resolution evaluation completed December 2:** All six offline SLAM reconstructions and nine corrected map-level Multi-SLAM comparisons have completed on the local workstation. Initial visual validation confirmed removal of the A720 rasterization artifact and improved B720 alignment. [Detailed experimental results and limitations](docs/dec02_resolution_experiments.md).

| Leader / follower samples | Observed union coverage | Additional follower area |
|---|---:|---:|
|1440 / 1440|51.6492%|2.6300 m²|
|1440 / 720|50.5974%|1.5075 m²|
|1440 / 360|49.6861%|0.5350 m²|

These comparisons use a common 106.72 m² data-derived rectangle, not surveyed laboratory area. With the leader fixed at full resolution, a 75% follower sample reduction retained approximately 96.2% of baseline observed-union coverage. This is not an RF throughput or map accuracy measurement. Scripts, maps, CSV results and figures are archived in [November 26 resolution experiments](experiments/nov26_resolution/).


The **November 26, 2026 experiment** is the earlier recording; a second analyzed recording was collected December 2. Two WheelTec robots operated **independent ROS 2 Humble / SLAM Toolbox pipelines** and were manually teleoperated through overlapping lab areas. Individual LiDAR recordings, a combined ROS 2 bag, separate occupancy maps, offline fusion outputs, and before/after live-fusion maps are archived in this repository.

**Implemented and observed:** independent SLAM, cross-robot ROS 2 LiDAR/map topic access over the lab Wi-Fi, offline occupancy-grid registration/fusion, and a live fused-map **preview** that updated following a controlled Robot A turn.

**Not yet validated:** independent ground-truth map alignment accuracy, online registration/refinement, connected inter-robot TF trees, runtime validation of the newly added freshness guards, autonomous exploration, or navigation suitability. **This is an experimental live occupancy-grid fusion prototype, not a shared joint-SLAM estimator or navigation-ready map.** These limits must be reported accurately in research outputs.

### Final November 26 datasets and deliverables

| Artifact | Repository path |
|---|---|
| Robot A raw LiDAR recording | `datasets/nov26/robot_a_lidar_20261126/` |
| Robot B raw LiDAR recording | `datasets/nov26/robot_b_lidar_20261126/` |
| Combined dual-robot ROS bag | `datasets/nov26/dual_slam_combined_20261126/` |
| Robot A/B final exported maps | `datasets/nov26/dual_slam_nov26_maps/` |
| Offline registration and fusion script | `scripts/dual_slam_fusion_nov26.py` |
| Live occupancy-grid fusion script | `scripts/dual_slam_live_fusion_nov26.py` |
| Offline and live fusion maps, overlays and snapshots | `results/nov26/` |
| Detailed setup, data, reproduction, measurements and limitations | [November 26 experiment guide](docs/nov26_experiment.md) |
| Commands for archived test procedures | [commands.md](commands.md) |
| Dated experimental observations | [lab_notes.md](lab_notes.md) |
| Earlier test history and old README | [Historical README archive](docs/historical_readme_pre_cleanup.md) |

**Historical November 26 data handoff:** The Robot B bag is `datasets/nov26/robot_b_lidar_20261126/`; raw LiDAR topic **`/robot_b/scan`**, normalized LiDAR topic **`/robot_b/scan_fixed`**. The combined bag also includes Robot B scan topics. Git LFS is required to retrieve the full `.db3` data (`git lfs pull`).

The combined recording lasted approximately **12 minutes 12 seconds**, with **81,152 messages across 12 topics**, approximately **459.6 MiB**. Exported Robot A and B grids measure **208 × 161** and **206 × 171** cells respectively, both **0.05 m/cell**.

## November 26 results — corrected offline diagnostics and historical live test

| Measurement | Recorded outcome |
|---|---:|
| Estimated registration rotation, Robot B → Robot A | **−2.50°** |
| Estimated registration translation, B → A | **(0.000, +0.700) m** |
| Obstacle proximity (algorithm diagnostic) | **0.8924** |
| Occupied/free conflict ratio (algorithm diagnostic) | **0.0147** |
| Known overlapping map cells | **19,395** |
| Registration objective score (algorithm diagnostic) | **2.0114** |
| Live fused grid dimensions / resolution | **480 × 480 / 0.05 m/cell** |
| Fusion publication interval | **approximately 5 seconds** |
| Known cells before → after a controlled Robot A turn | **21,278 → 22,344** |
| Occupied cells before → after the turn | **1,826 → 1,860** |

The registration values are outputs of the offline optimization, **not independent measurements of physical alignment error**. The live cell counts show the fused output changed during the experiment, but do not prove map accuracy, input freshness, or each robot's independent contribution.

### Architecture and relevant topics

| Component | Robot A | Robot B |
|---|---|---|
| Jetson / SSH | `wheeltec@192.168.0.224` | `wheeltec@192.168.0.138` |
| Unified launch | `~/robot_a_all.launch.py` | `~/robot_b_all.launch.py` |
| Original LiDAR scan | `/robot_a/scan` | `/robot_b/scan` |
| Normalized scan | `/robot_a/scan_fixed` | `/robot_b/scan_fixed` |
| Independent occupancy map | `/robot_a/map` | `/robot_b/map` |

The live preview node runs on Robot A and **subscribes to both occupancy maps**. It applies the **fixed experimental** B→A transform estimated from the November 26 saved maps, and publishes `/dual_slam/fused_map_preview` with frame `robot_a/map`. This node does **not** directly merge raw LiDAR scans, compute a live transform, or publish a connecting inter-robot TF. Robot B's motion-command topic was observed as the global `/cmd_vel`; use appropriate safety checks if modifying the system.

## Reproduce offline map fusion without new robot data

The November 26 offline script reads its input maps **relative to the current working directory**, so run it from the **repository root**. Python packages required: `numpy`, `scipy`, `opencv-python`, `PyYAML`.

On Windows PowerShell with Python installed:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install numpy scipy opencv-python PyYAML
.\.venv\Scripts\python.exe .\scripts\dual_slam_fusion_nov26.py
```

It reads from `datasets/nov26/dual_slam_nov26_maps/` and writes generated `dual_slam_nov26_*` outputs to the repository root. The committed offline artifacts under `results/nov26/` predate the classification and rasterization corrections; do not treat them as corrected results or overwrite source data.

To retrieve large ROS bags on a machine with Git LFS:

```bash
git lfs install
git lfs pull
```

Read [the experiment guide](docs/nov26_experiment.md) for complete source-data descriptions, test commands, interpretation and limitations. ROS 2 bag inspection needs a configured ROS 2 environment; ordinary Windows PowerShell alone is insufficient.

## Remaining offline research and publication tasks

See [November 26 resolution analysis completed December 2](docs/dec02_resolution_experiments.md) for the six completed reconstructions, corrected nine-combination results, and outstanding validation. The intended USRP B210 architecture transmits adapted follower scans to the leader; the demonstrated map-level fusion is an intermediate prototype, not verified end-to-end RF scan integration.

1. Both offline experiment sets are synchronized; preserve archived pre-correction outputs separately. Use the December 2 follower scan dataset for the RF team; see the RF handoff guide.
2. Develop and test recorded-data leader-side incremental map accumulation. Controlled split-area exploration and actual RF-received LiDAR integration remain outstanding. The trajectory analysis indicates substantial overlap and partially distinct paths, not a controlled split-area experiment.
3. Evaluate the B→A map transform against an **independent reference, if available**; otherwise explicitly report that ground-truth accuracy is unavailable.
4. Explain disconnected TF trees, fixed alignment, input freshness and synchronization limitations, and why the fused map is not navigation-ready.
5. Include methodology, figures, measurements, limitations and appropriately bounded conclusions in the planned five-page conference paper due **December 6, 2026**.

**No additional physical mapping or recording session is required for the completed offline comparisons.** The live preview now has configurable receipt-age and header-skew guards (not hardware-tested). RF B210 communication work is separately handled by Noman and Gaurav.

## Provenance and historical records

The November 26 raw datasets and maps were merged through **PR #2**; the offline/live fusion scripts and saved results through **PR #3**; the initial documentation update through **PR #4**. Prior November 13 and November 18 experiments are preserved in [lab_notes.md](lab_notes.md) and the [historical README archive](docs/historical_readme_pre_cleanup.md). Those records include **older** map dimensions, topic names, transform estimates and incomplete milestone lists. **They are not the current November 26 experiment status.**

**Repository:** https://github.com/benjaminventurazaldana/rosbot-dual-slam

## December 2, 2026 - Separate-Entrance Experiment

A second cooperative mapping experiment was conducted with
the robots starting at separate laboratory entrances,
approximately 4.3434 meters apart.

### Completed Work

- New combined ROS 2 dataset containing 60,061 messages.
- Six independent SLAM reconstructions at 1440, 720,
  and 360 LiDAR samples per revolution.
- Five map registration transformations.
- Nine Multi-SLAM angular-resolution comparisons.
- Six research figures, including the individual coverage comparison.
- Reproducible processing and analysis scripts.

### Key Findings

- Full-resolution combined observed coverage: 58.89%.
- Additional area contributed by Robot B: 7.92 m2.
- November 26 additional area from Robot B: 2.63 m2.
- Approximately threefold increase in unique follower observed area in these two runs; this is not a controlled causal comparison.
- A 75% reduction in follower LiDAR samples retained
  92.84% of baseline combined observed coverage.

The experiments use different evaluation regions and
exploration trajectories. Coverage is not a measure of
absolute mapping accuracy. RF transmission measurements
and end-to-end RF integration remain pending.

### December 2 Resources

- [Offline validation reports](experiments/dec02_resolution/results/verification/) — 16,701 LiDAR messages decoded without errors; six aligned maps, nine fused maps and nine coverage images reproduced exactly using archived transforms. This does not independently reproduce SLAM or validate physical registration accuracy.

- [RF data handoff for Noman and Gaurav](docs/rf_data_handoff.md)
- [Dataset inventory and checksums](docs/dataset_inventory.md)
- [Reproduction and validation guide](docs/reproduction.md)

- [Experiment documentation](experiments/dec02_resolution/README.md)
- [Original dataset](datasets/dec02/)
- [Reconstructed maps](experiments/dec02_resolution/maps/)
- [Registration transformations](experiments/dec02_resolution/results/registration/)
- [Quantitative results](experiments/dec02_resolution/results/coverage_corrected/)
- [Research figures](experiments/dec02_resolution/results/paper_figures/)
- [Experiment scripts](experiments/dec02_resolution/scripts/)

The November 26 experiments remain preserved for comparison. Historical offline exporters had a vertical orientation defect; current offline code corrects it without rewriting archived binary results.
