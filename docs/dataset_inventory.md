# Source dataset inventory

Original databases are immutable Git LFS objects. These SHA-256 identifiers were recorded from source verification and LFS pointers; downloading the full objects and hashing them is the independent content check.

| Database relative to datasets/ | SHA-256 |
|---|---|
| dec02/dual_slam_low_overlap_20261202_run05/dual_slam_low_overlap_20261202_run05_0.db3 | f5e7a0f1f5ebc84fc0d0b38217963b51df82e9f01c42b06e5dcf7be6ef6341d5 |
| nov26/dual_slam_combined_20261126/dual_slam_combined_20261126_0.db3 | ea935c5a73ae8a267f6d4fdb4c0153eaa55932bf83a306479fcdcbce6c16e998 |
| nov26/robot_a_lidar_20261126/robot_a_lidar_20261126_0.db3 | e5f18dd1698d982051d31f8de103c486df4dfdf7f9ee327cb389de143e15f4c6 |
| nov26/robot_b_lidar_20261126/robot_b_lidar_20261126_0.db3 | bbb81707f1a40a18e8d9e49d0aec045b4ac2d674232b8adc71cab065a21373f8 |

Use git lfs pull, sha256sum, and ros2 bag info. Retain metadata.yaml beside each database. December 2 Run 05: 60061 messages, 370.209961301 seconds, 247164928 bytes. November 26 combined: 81152 messages, 732.124692096 seconds. Generated replay bags are intentionally omitted.

See [RF handoff](rf_data_handoff.md), [November 26 analysis](dec02_resolution_experiments.md) and [December 2 analysis](../experiments/dec02_resolution/README.md).
