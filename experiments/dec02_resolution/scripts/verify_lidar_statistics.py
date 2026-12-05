import sqlite3
import numpy as np
from pathlib import Path
from collections import Counter
from rosbags.typesys import Stores, get_typestore

database_path = Path(
    "datasets/dec02/dual_slam_low_overlap_20261202_run05/"
    "dual_slam_low_overlap_20261202_run05_0.db3"
)

connection = sqlite3.connect(
    database_path.resolve().as_uri() + "?mode=ro",
    uri=True
)

typestore = get_typestore(Stores.ROS2_HUMBLE)

scan_topics = [
    "/robot_a/scan",
    "/robot_b/scan",
    "/robot_a/scan_fixed",
    "/robot_b/scan_fixed"
]

total_decoded = 0
total_failed = 0

for topic_name in scan_topics:

    records = connection.execute("""
        SELECT messages.timestamp, messages.data
        FROM messages
        JOIN topics ON messages.topic_id = topics.id
        WHERE topics.name = ?
        ORDER BY messages.timestamp
    """, (topic_name,))

    sample_counts = Counter()
    angular_increments = []
    valid_percentages = []
    total_samples = 0
    total_valid = 0
    decoded_scans = 0
    failed_scans = 0
    minimum_distance = float("inf")
    maximum_distance = float("-inf")

    for timestamp, serialized_data in records:
        try:
            scan = typestore.deserialize_cdr(
                serialized_data,
                "sensor_msgs/msg/LaserScan"
            )
        except Exception as error:
            failed_scans += 1
            print(f"Decode error at {timestamp}: {error}")
            continue

        ranges = np.asarray(scan.ranges)

        valid_ranges = ranges[
            np.isfinite(ranges)
            & (ranges >= scan.range_min)
            & (ranges <= scan.range_max)
        ]

        sample_counts[len(ranges)] += 1
        angular_increments.append(
            np.degrees(scan.angle_increment)
        )

        total_samples += len(ranges)
        total_valid += len(valid_ranges)
        decoded_scans += 1

        if len(ranges):
            valid_percentages.append(
                100 * len(valid_ranges) / len(ranges)
            )

        if len(valid_ranges):
            minimum_distance = min(
                minimum_distance, float(valid_ranges.min())
            )
            maximum_distance = max(
                maximum_distance, float(valid_ranges.max())
            )

    total_decoded += decoded_scans
    total_failed += failed_scans

    print("\n" + "=" * 65)
    print(f"Topic: {topic_name}")
    print(f"Successfully decoded scans: {decoded_scans}")
    print(f"Failed scans: {failed_scans}")
    print(f"Sample count distribution: {dict(sorted(sample_counts.items()))}")
    print(f"Total range samples: {total_samples:,}")
    print(f"Valid range measurements: {total_valid:,}")
    print(f"Invalid range measurements: {total_samples-total_valid:,}")

    if angular_increments:
        print(f"Minimum angular increment: {min(angular_increments):.6f} degrees")
        print(f"Maximum angular increment: {max(angular_increments):.6f} degrees")
        print(f"Mean angular increment: {np.mean(angular_increments):.6f} degrees")

    if total_samples:
        print(f"Overall valid measurement percentage: {100*total_valid/total_samples:.2f}%")

    if total_valid:
        print(f"Closest valid distance: {minimum_distance:.4f} m")
        print(f"Farthest valid distance: {maximum_distance:.4f} m")

print("\n" + "=" * 65)
print("FINAL VERIFICATION")
print(f"Total decoded LiDAR scans: {total_decoded:,}")
print(f"Total failed scans: {total_failed:,}")

connection.close()

raise SystemExit(0 if total_failed == 0 and total_decoded == 16701 else 1)
