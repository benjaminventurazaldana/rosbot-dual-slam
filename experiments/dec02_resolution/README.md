# December 2, 2026 - Cooperative Multi-Robot Mapping

## Objective

Evaluate cooperative mapping with separate starting entrances and intended reduced overlap between
two robots and investigate the effect of LiDAR angular
resolution on individual and combined observed coverage.

## Experimental Setup

- Robot A: Leader, guitar-side entrance.
- Robot B: Follower, treadmill-side entrance.
- Both robots initially faced into the laboratory.
- Each entrance was 46 inches wide.
- Separating wall: 125 inches.
- From the hallway facing into the room, A is on the right and B is on the left (positive ROS Y relative to A).
- Estimated center-to-center separation: 4.3434 m.
- Initial B-to-A translation: (0, +4.3434) m.
- Initial relative heading: 0 degrees.
- Robots were manually operated sequentially.

Run 05 was selected for analysis. Earlier attempts were
excluded from the final experimental dataset.

## Recorded Dataset

- Date: December 2, 2026.
- Duration: 370.21 seconds.
- Database size: 235.7 MiB.
- Total ROS messages: 60,061.
- Robot A raw scans: 4,434.
- Robot B raw scans: 3,915.
- Robot A normalized scans: 4,418.
- Robot B normalized scans: 3,934.
- Robot A odometry messages: 6,008.
- Robot B odometry messages: 6,272.
- Individual map messages: 75 per robot.
- TF messages: 30,922.
- Static TF messages: 8.

The original database was transferred to the workstation
and verified using matching SHA-256 checksums.

## Software and Methodology

- ROS 2 Humble.
- Ubuntu 22.04.
- SLAM Toolbox, asynchronous pose-graph SLAM.
- Ceres Solver for nonlinear optimization.
- Occupancy-grid resolution: 0.05 m per cell.
- Timestamp-corrected offline replay.
- Playback rate: 0.5x for all six reconstructions.
- Coarse-to-fine rigid map registration.
- Conservative occupancy-grid fusion.

The normalized LiDAR scans were evaluated at three
nominal angular resolutions:

| Samples | Angular spacing |
|---:|---:|
| 1440 | 0.25 degrees |
| 720 | 0.50 degrees |
| 360 | 1.00 degrees |

Downsampling retains every second or fourth measurement
while preserving scan counts and odometry.

## Registration

The transforms below use the existing empirical pixel-affine convention, not surveyed poses. Registration diagnostics use a neighborhood tolerance; exact occupancy conflicts in the CSV use overlapping known cells as denominator.

All maps were registered into the Robot A baseline frame.

| Moving map | Reference | Rotation | X (m) | Y (m) |
|---|---|---:|---:|---:|
| A720 | A1440 | 0.0 | 0.0 | 0.0 |
| A360 | A1440 | 0.5 | 0.0 | 0.0 |
| B720 | B1440 | 0.0 | 0.0 | 0.0 |
| B360 | B1440 | 0.0 | 0.0 | 0.0 |
| B1440 | A1440 | 5.5 | -0.20 | 4.2934 |

Registration diagnostics are stored in
results/registration/registration_transforms.json.

## Individual Observed Area

| Samples | Robot A (m2) | Robot B (m2) |
|---:|---:|---:|
| 1440 | 42.7300 | 42.9725 |
| 720 | 38.3175 | 39.1175 |
| 360 | 32.4325 | 29.9250 |

These values are calculated from the native reconstructed
maps before alignment.

## Multi-SLAM Results

The fixed data-derived evaluation rectangle (not surveyed floor area) contains 34,402 cells,
representing 86.005 square meters.

| A samples | B samples | A coverage | B coverage | Combined | Fused |
|---:|---:|---:|---:|---:|---:|
| 1440 | 1440 | 49.68% | 49.94% | 58.89% | 57.73% |
| 1440 | 720 | 49.68% | 45.46% | 57.40% | 56.44% |
| 1440 | 360 | 49.68% | 34.77% | 54.67% | 53.99% |
| 720 | 1440 | 44.55% | 49.94% | 56.81% | 55.89% |
| 720 | 720 | 44.55% | 45.46% | 55.10% | 54.35% |
| 720 | 360 | 44.55% | 34.77% | 51.94% | 51.39% |
| 360 | 1440 | 37.71% | 49.94% | 54.64% | 53.77% |
| 360 | 720 | 37.71% | 45.46% | 52.60% | 51.91% |
| 360 | 360 | 37.71% | 34.77% | 48.75% | 48.28% |

Combined coverage counts the union of observed cells.
Fused coverage excludes conflicting occupancy classifications.

## Comparison With November 26

With Robot A fixed at full resolution:

| B samples | Nov. 26 B-only area | Dec. 2 B-only area |
|---:|---:|---:|
| 1440 | 2.63 m2 | 7.92 m2 |
| 720 | 1.51 m2 | 6.63 m2 |
| 360 | 0.54 m2 | 4.29 m2 |

The December 2 experiment achieved approximately three
times the unique follower contribution at full resolution.

Reducing follower LiDAR samples by 75% retained 92.84%
of December 2 baseline combined observed coverage.

## Reproduction

Run commands from the repository root.

In Ubuntu 22.04 with ROS 2 Humble:

    source /opt/ros/humble/setup.bash
    export ROS_DOMAIN_ID=87
    python3 experiments/dec02_resolution/scripts/build_robot_a_replay.py
    python3 experiments/dec02_resolution/scripts/build_robot_b_replay.py
    python3 experiments/dec02_resolution/scripts/downsample_robot_a.py
    python3 experiments/dec02_resolution/scripts/downsample_robot_b.py
    python3 experiments/dec02_resolution/scripts/run_remaining_maps.py

Using Python with NumPy, OpenCV, SciPy, PyYAML and Matplotlib:

    python experiments/dec02_resolution/scripts/register_maps.py
    python experiments/dec02_resolution/scripts/analyze_multi_slam_corrected.py
    python experiments/dec02_resolution/scripts/generate_paper_figures.py

The coverage analysis reads the recorded registration JSON. Repeating registration may change that JSON and hence subsequent results; preserve the archived results before rerunning. The reconstruction runner skips existing complete map pairs; use a separate checkout with maps and generated bags moved aside to reconstruct from scratch. Retrieve the source database with `git lfs pull` first.

Generated replay databases are excluded from Git because
they can be reconstructed from the original recording.

## Limitations

- Significant shared coverage remains.
- Registration is estimated rather than surveyed ground truth.
- Coverage measures observed space, not mapping accuracy.
- Unobserved cells are not necessarily physically occluded.
- November 26 and December 2 use different evaluation regions.
- The runs also differ in duration and exploration paths.
- RF transmission times remain pending.
- Actual RF-received LiDAR integration is not yet demonstrated.
- A single selected run per recording is not a statistical repeatability test.
- Nearest-neighbor warping changes B observed counts by 8, 9 and 7 cells respectively.
- The saved original-map fusion preview uses a different transform (4.5 degrees, -0.15 m, +4.3434 m) and cleanup policy from the nine reconstructed-map comparisons. Its historical PGM export has an orientation/path defect; do not use it for navigation. The corrected export function produces a new map when explicitly run.

## Results

- results/coverage_corrected: CSV and aligned coverage maps.
- results/registration: Registration transformations.
- results/paper_figures: Six figures in PNG and PDF formats, including the individual coverage comparison.
- maps: Six reconstructed occupancy maps and YAML metadata.

## Offline validation audit

The December 4 audit reproduced all 24 exported images with zero mismatched pixels and decoded 16,701 raw and normalized LiDAR messages without deserialization errors. Baseline scan and odometry payloads matched the original recording; reduced scan range arrays, header timestamps and frame IDs matched expected decimation. See [execution reports](results/verification/) and [validation instructions](../../docs/reproduction.md#december-2-offline-audit). These checks do not independently rerun SLAM, optimize registration, verify all reduced scan metadata or TF payloads, or establish RF or ground-truth accuracy. Each Robot B replay log reports a dropped scan at the same startup timestamp; all six map exports succeeded.
