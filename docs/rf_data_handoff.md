# RF data handoff — Noman and Gaurav

Use the December 2 Run 05 combined recording for the new separate-entrance experiment. The November 26 recording remains available for comparison. No physical robots are required for offline transmission experiments.

## Retrieve the data

```bash
git clone https://github.com/benjaminventurazaldana/rosbot-dual-slam.git
cd rosbot-dual-slam
git lfs install
git lfs pull --include="datasets/dec02/**"
sha256sum datasets/dec02/dual_slam_low_overlap_20261202_run05/*.db3
source /opt/ros/humble/setup.bash
ros2 bag info datasets/dec02/dual_slam_low_overlap_20261202_run05
```

Expected SHA-256: `f5e7a0f1f5ebc84fc0d0b38217963b51df82e9f01c42b06e5dcf7be6ef6341d5`. Expected size 247164928 bytes.

## Follower topics

| Topic | Type | Messages |
|---|---|---:|
| /robot_b/scan | sensor_msgs/msg/LaserScan | 3915 |
| /robot_b/scan_fixed | sensor_msgs/msg/LaserScan | 3934 |
| /robot_b/odom_combined | nav_msgs/msg/Odometry | 6272 |
| /robot_b/map | nav_msgs/msg/OccupancyGrid | 75 |

Use normalized scans for the controlled 1440/720/360-sample comparison; raw and normalized streams have different counts and must not be assumed one-to-one. Preserve the LaserScan header, angular and timing metadata, range limits, ranges and intensities (if present). CDR is the recorded serialization, not a prescribed RF wire format.

## Produce the three follower replay bags

From the root on Ubuntu 22.04 with ROS 2 Humble:

```bash
python3 experiments/dec02_resolution/scripts/build_robot_b_replay.py
python3 experiments/dec02_resolution/scripts/downsample_robot_b.py
```

Output directories under experiments/dec02_resolution/bags/: robot_b_timestamp_corrected, robot_b_720, robot_b_360. Each contains 3934 normalized scans, plus odometry and TF. The generators refuse to overwrite existing outputs. For an isolated scan-only ROS playback, use:

```bash
export ROS_DOMAIN_ID=87
ros2 bag play experiments/dec02_resolution/bags/robot_b_720 --topics /robot_b/scan_fixed
```

Choose the corresponding directory for the other resolutions. Do not replay into a live robot network.

## Measurements requested

For each resolution record actual serialized payload bytes, framing overhead, transmission configuration, offered and delivered scan counts, loss, useful throughput, and measured latency or transfer duration with the measurement boundary and clock method explicitly defined. Preserve received scan data and metadata for subsequent leader-side SLAM validation. Distinguish sample reduction from measured airtime savings; neither map coverage nor bag size measures radio latency. No RF results are claimed yet. Coordinate the wire format and receiver interface before integration.

The November 26 standalone follower bag is under datasets/nov26/robot_b_lidar_20261126; its combined bag is under datasets/nov26/dual_slam_combined_20261126.
