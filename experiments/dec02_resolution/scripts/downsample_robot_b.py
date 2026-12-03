#!/usr/bin/env python3

import sqlite3
from pathlib import Path

import rosbag2_py
from rclpy.serialization import deserialize_message, serialize_message
from sensor_msgs.msg import LaserScan

source_database = Path(
    "experiments/dec02_resolution/bags/"
    "robot_b_timestamp_corrected/"
    "robot_b_timestamp_corrected_0.db3"
)

output_directory = Path(
    "experiments/dec02_resolution/bags"
)

configurations = {
    720: 2,
    360: 4,
}

connection = sqlite3.connect(
    f"file:{source_database}?mode=ro",
    uri=True
)

topics = connection.execute("""
    SELECT id, name, type, offered_qos_profiles
    FROM topics
""").fetchall()

topic_names = {
    topic_id: name
    for topic_id, name, _, _ in topics
}

for target_samples, sampling_factor in configurations.items():
    output_path = output_directory / f"robot_b_{target_samples}"

    if output_path.exists():
        raise RuntimeError(
            f"Output already exists: {output_path}. "
            "Refusing to overwrite experiment data."
        )

    writer = rosbag2_py.SequentialWriter()

    writer.open(
        rosbag2_py.StorageOptions(
            uri=str(output_path),
            storage_id="sqlite3"
        ),
        rosbag2_py.ConverterOptions(
            input_serialization_format="cdr",
            output_serialization_format="cdr"
        )
    )

    for _, name, message_type, qos in topics:
        writer.create_topic(
            rosbag2_py.TopicMetadata(
                name=name,
                type=message_type,
                serialization_format="cdr",
                offered_qos_profiles=qos or ""
            )
        )

    scan_count = 0
    message_count = 0

    cursor = connection.execute("""
        SELECT topic_id, timestamp, data
        FROM messages
        ORDER BY timestamp, id
    """)

    for topic_id, timestamp, data in cursor:
        topic_name = topic_names[topic_id]

        if topic_name == "/robot_b/scan_fixed":
            scan = deserialize_message(data, LaserScan)

            if len(scan.ranges) != 1440:
                raise ValueError(
                    f"Unexpected scan size: {len(scan.ranges)}"
                )

            scan.ranges = scan.ranges[::sampling_factor]

            if scan.intensities:
                scan.intensities = scan.intensities[::sampling_factor]

            scan.angle_increment *= sampling_factor

            scan.angle_max = (
                scan.angle_min
                + (len(scan.ranges) - 1) * scan.angle_increment
            )

            scan.time_increment *= sampling_factor

            if len(scan.ranges) != target_samples:
                raise ValueError("Incorrect downsampled scan size")

            data = serialize_message(scan)
            scan_count += 1

        writer.write(topic_name, data, timestamp)
        message_count += 1

    del writer

    print(
        f"Created {output_path}: "
        f"{scan_count:,} scans, "
        f"{target_samples} samples/scan, "
        f"{message_count:,} total messages"
    )

connection.close()
print("Both downsampled replay bags created successfully.")
