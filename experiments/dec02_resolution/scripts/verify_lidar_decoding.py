import sqlite3
import numpy as np
from pathlib import Path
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

for topic_name in scan_topics:
    record = connection.execute("""
        SELECT messages.timestamp, messages.data
        FROM messages
        JOIN topics ON messages.topic_id = topics.id
        WHERE topics.name = ?
        ORDER BY messages.timestamp
        LIMIT 1
    """, (topic_name,)).fetchone()

    if record is None:
        print(f"No messages found: {topic_name}")
        continue

    timestamp, serialized_data = record

    scan = typestore.deserialize_cdr(
        serialized_data,
        "sensor_msgs/msg/LaserScan"
    )

    ranges = np.asarray(scan.ranges)

    valid_ranges = ranges[
        np.isfinite(ranges)
        & (ranges >= scan.range_min)
        & (ranges <= scan.range_max)
    ]

    print("\n" + "=" * 60)
    print(f"Topic: {topic_name}")
    print(f"Frame ID: {scan.header.frame_id}")
    print(f"Timestamp (ns): {timestamp}")
    print(f"Range samples: {len(ranges)}")
    print(f"Angular increment (degrees): {np.degrees(scan.angle_increment):.6f}")
    print(f"Minimum angle (degrees): {np.degrees(scan.angle_min):.6f}")
    print(f"Maximum angle (degrees): {np.degrees(scan.angle_max):.6f}")
    print(f"Sensor minimum range (m): {scan.range_min:.4f}")
    print(f"Sensor maximum range (m): {scan.range_max:.4f}")
    print(f"Valid measurements: {len(valid_ranges)}")
    print(f"Invalid measurements: {len(ranges) - len(valid_ranges)}")

    if len(valid_ranges) > 0:
        print(f"Closest measured distance (m): {valid_ranges.min():.4f}")
        print(f"Farthest measured distance (m): {valid_ranges.max():.4f}")
        print(f"First 20 valid distances (m): {valid_ranges[:20]}")

connection.close()
