# December 2, 2026 — Offline Multi-SLAM resolution experiments

**Project:** Cooperative Multi-Robot Mapping: A Dual-SLAM Approach via Wireless Edge Computing  
**Lab:** TWIST Lab, University of Texas at Arlington  
**Research lead:** Dr. Debashri Roy  
**Status:** Work in progress. This document records verified intermediate results and planned analyses; it does not claim that all resolution experiments are complete.

## Architecture and responsibility boundaries

Robot A is the leader and Robot B is the follower in the proposed end-to-end RF-assisted mapping architecture. The intended RF path uses USRP B210 radios to transmit Robot B's adapted LiDAR measurements and metadata to Robot A for leader-side integration. The communication experiments are being evaluated separately by collaborators using recorded ROS 2 LiDAR data. Successful end-to-end radio-to-SLAM integration has **not** yet been verified.

The **demonstrated** baseline is a map-level Multi-SLAM prototype: independent ROS 2 Humble SLAM Toolbox mapping for each robot, rigid registration of saved occupancy grids, and conservative map fusion. A live fused-map *preview* previously ran on Robot A with a fixed B-to-A transform; it was not a jointly optimized pose graph or a navigation-certified global map. Robot motion was manually controlled during the recordings.

## November 26 data and LiDAR angular resolution

The November 26 combined bag contains 81,152 messages over approximately 732 seconds. Relevant normalized scan counts are:

| Source | Normalized samples per scan | Approximate angular increment | Scans in the selected recording |
|---|---:|---:|---:|
| Robot A `/robot_a/scan_fixed` | 1,440 | 0.250000° | 8,768 |
| Robot B `/robot_b/scan_fixed` | 1,440 | 0.250174° | 7,411 |

Recorded raw LiDAR angular increments are approximately 0.216° (variable). Robot B's normalized scan metadata spans both 0° and 360°, so its angular increment differs slightly from Robot A's. Robot B's recorded `time_increment` and `scan_time` are both zero and must not be invented during processing.

The controlled angular-downsampling configurations are **1,440 (~0.25°), 720 (~0.5°), and 360 (~1°)** samples per scan. Downsampling takes every second/fourth angular sample respectively, preserves original message timestamps and odometry, and updates scan angular metadata. This is offline LiDAR-resolution evaluation, not proof of RF throughput adaptation.

## Timestamp-corrected replay

The original recording contains arrival-time offsets relative to sensor headers. Median offsets observed:

| Source | Median bag-time minus sensor-header-time |
|---|---:|
| Robot A normalized LiDAR | 0.010 s |
| Robot A odometry | 0.110 s |
| Robot B normalized LiDAR | 0.808 s |
| Robot B odometry | 0.827 s |

Separate offline replay bags are created using measurement-header timestamps, original static transforms, and odometry-derived `/tf` messages. The raw November 26 bag is not modified.

All six local replay datasets were created in `experiments/nov26_resolution/bags/`. These locally created files are **not necessarily committed to GitHub**; they can be large. Local scripts currently used include:

- `experiments/nov26_resolution/scripts/build_robot_a_replay.py`
- `experiments/nov26_resolution/scripts/build_robot_b_replay.py`
- `experiments/nov26_resolution/scripts/downsample_robot_a.py`
- `experiments/nov26_resolution/scripts/downsample_robot_b.py`
- `experiments/nov26_resolution/scripts/run_remaining_maps.py`
- `experiments/nov26_resolution/scripts/analyze_multi_slam.py`

**Note:** The list documents scripts reported on the local workstation; it does **not** imply that those scripts were uploaded in this commit.

## Verified offline fusion baseline (corrected occupancy classification)

`scripts/dual_slam_fusion_nov26.py` previously contained a map-loading classification bug that treated PGM values `>= 205` as free, incorrectly converting unknown (205) to free. The corrected local script classifies PGM `>= 250` as free, `<= 100` as occupied, and intermediate values as unknown. The correction has been executed locally and reproduced.

Corrected outputs from the November 26 saved-map fusion:

| Metric | Corrected result |
|---|---:|
| Rigid alignment rotation, Robot B → Robot A | −2.50° |
| X translation | 0.000 m |
| Y translation | +0.700 m |
| Obstacle proximity score | 0.8924 |
| Registration conflict ratio | 0.0147 (1.47%) |
| Known-cell overlap | 19,395 cells |
| Registration objective | 2.0114 |

The conflict ratio is an algorithm-specific registration diagnostic with an obstacle-neighborhood tolerance, **not** physical map error or accuracy.

For the provisional common rectangular evaluation area used in the corrected baseline analysis (**34,736 cells at 0.05 m/cell**):

| Metric | Cells | Percent of provisional rectangle |
|---|---:|---:|
| Robot A observed | 20,964 | 60.35% |
| Robot B observed, aligned | 20,355 | 58.60% |
| Joint observed union | 21,924 | 63.12% |
| Observed only by Robot B | 960 | 2.76 percentage points added |
| Unobserved by either robot | 12,812 | 36.88% |
| Fused output known cells after conservative conflict handling | 21,326 | 61.39% |

The rectangle is **not** an independently surveyed laboratory floor plan. These measurements quantify occupancy-grid observability relative to that specific evaluation region, not percentage of true room area. Unknown cells do not automatically imply physical LiDAR occlusion. Union-of-observations coverage and known coverage of the conservative fused output are different metrics.

## December 2 controlled reconstruction — verified state at documentation time

1. All six timestamp-corrected and downsampled replay bags were generated locally. Robot A bags contain 8,768 scans per resolution; Robot B bags contain 7,411.
2. The **Robot A 1,440-sample final reconstructed map** was saved locally: `experiments/nov26_resolution/maps/robot_a_1440_final.pgm` and `.yaml`. It measures **231 × 184 cells**, at **0.05 m/cell**, with **19,223 free**, **1,773 occupied**, and **21,508 unknown** cells (20,996 observed).
3. The **Robot A 720-sample reconstruction** was started, and its `/map` occupancy grid was confirmed to change between two snapshots. At the latest reported check, its final map had not yet been saved.
4. The automated sequential runner was configured to execute A720, A360, B1440, B720, and B360 and to save final PGM/YAML outputs. At the time this note was written, the remaining five final maps were **not verified complete**.
5. The local analysis script was syntax-checked and prepared to compare all **nine** A/B angular-resolution combinations after all six maps exist. Its numerical outputs were **not yet available**.

The local runner operates in `ROS_DOMAIN_ID=87` to isolate it from the earlier baseline process. In testing, the Robot A 720-sample run published `/map`; changes in occupancy-grid contents were confirmed. A final output file by itself is not proof that all LiDAR messages were processed.

## Method for resolution comparisons

For each A/B resolution pair, rasterize at a fixed 5 cm scale, align Robot B to Robot A, calculate separate observed-cell coverage, overlap, union, and unobserved area within the **same fixed evaluation region**; then conservatively fuse occupancy classifications and record conflicts. Hold registration fixed from the 1,440/1,440 baseline for a controlled initial comparison, while reporting per-pair alignment diagnostics and inspecting overlays for misregistration.

The metrics of interest are:

```text
C_A       = |K_A intersect E| / |E|
C_B       = |K_B intersect E| / |E|
C_union   = |(K_A union K_B) intersect E| / |E|
C_B_added = |(K_B minus K_A) intersect E| / |E|
U         = 1 - C_union
```

Where `K_A` and `K_B` are known (free or occupied) occupancy cells in a common reference grid and `E` is a fixed evaluation region. If the fusion marks conflicting observed cells unknown, separately report `C_fused`.

**To complete before reporting research claims:** obtain all six final reconstructions, verify each run's completeness, inspect pairwise map registrations, produce nine-row measured results and comparison figures, distinguish unknown space from physical occlusion, and add communication times only when verified by the RF team. Do not invent any missing measurements.

## Existing GitHub README caveat

At the time this document was added, `README.md` still reported the **pre-correction** 4.18% conflict ratio, 0.8262 obstacle proximity, and 32,814 overlap from the earlier unknown-as-free interpretation. Those numbers should not be used as the corrected baseline. This progress note documents the revised local measurements pending an audited code-and-artifact sync.
