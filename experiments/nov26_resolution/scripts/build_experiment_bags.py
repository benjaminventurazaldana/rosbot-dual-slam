#!/usr/bin/env python3
"""
Reproducible ROS 2 Humble bag builder for multi-robot LiDAR resolution experiments.
Reads the original November 26 dataset in read-only mode and generates three
header-timestamp-synchronized SQLite3 rosbags (1440, 720, and 360 samples/rev).
"""

import argparse
import math
import shutil
from pathlib import Path
from typing import Dict, List, Tuple

import rosbag2_py
from rclpy.serialization import deserialize_message, serialize_message
from rosidl_runtime_py.utilities import get_message


# ROS 2 Humble YAML QoS profile matching tf2_ros static_transform_broadcaster
# (RELIABLE=1, TRANSIENT_LOCAL=1, KEEP_LAST=1, depth=100)
TF_STATIC_QOS_YAML = """- history: 1
  depth: 100
  reliability: 1
  durability: 1
  deadline:
    sec: 9223372036
    nsec: 854775807
  lifespan:
    sec: 9223372036
    nsec: 854775807
  liveliness: 1
  liveliness_lease_duration:
    sec: 9223372036
    nsec: 854775807
  avoid_ros_namespace_conventions: false
"""

ALLOWED_INPUT_TOPICS = {
    "/tf_static",
    "/robot_a/odom_combined",
    "/robot_b/odom_combined",
    "/robot_a/scan_fixed",
    "/robot_b/scan_fixed",
}

OUTPUT_TOPICS: List[Tuple[str, str, str]] = [
    ("/tf_static", "tf2_msgs/msg/TFMessage", TF_STATIC_QOS_YAML),
    ("/tf", "tf2_msgs/msg/TFMessage", ""),
    ("/robot_a/odom_combined", "nav_msgs/msg/Odometry", ""),
    ("/robot_b/odom_combined", "nav_msgs/msg/Odometry", ""),
    ("/robot_a/scan_fixed", "sensor_msgs/msg/LaserScan", ""),
    ("/robot_b/scan_fixed", "sensor_msgs/msg/LaserScan", ""),
]


def stamp_to_ns(stamp) -> int:
    return int(stamp.sec) * 1_000_000_000 + int(stamp.nanosec)


def odom_to_tf_bytes(odom_msg, tf_msg_cls, transform_stamped_cls) -> bytes:
    tf_msg = tf_msg_cls()
    ts = transform_stamped_cls()
    ts.header.stamp = odom_msg.header.stamp
    ts.header.frame_id = odom_msg.header.frame_id
    ts.child_frame_id = odom_msg.child_frame_id
    ts.transform.translation.x = odom_msg.pose.pose.position.x
    ts.transform.translation.y = odom_msg.pose.pose.position.y
    ts.transform.translation.z = odom_msg.pose.pose.position.z
    ts.transform.rotation = odom_msg.pose.pose.orientation
    tf_msg.transforms.append(ts)
    return serialize_message(tf_msg)


def downsample_laserscan(scan_msg, factor: int):
    """
    Decimates a 1440-sample LaserScan by integer factor k in {1, 2, 4} while
    maintaining exact geometric and timing consistency across angle_min,
    angle_max, angle_increment, time_increment, ranges, and intensities.
    """
    if factor == 1:
        return scan_msg

    orig_count = len(scan_msg.ranges)
    if orig_count % factor != 0:
        raise ValueError(
            f"Scan sample count {orig_count} is not divisible by factor {factor}"
        )

    decimated_ranges = list(scan_msg.ranges[::factor])
    decimated_intensities = (
        list(scan_msg.intensities[::factor]) if len(scan_msg.intensities) == orig_count else []
    )

    new_increment = float(scan_msg.angle_increment * factor)
    new_angle_max = float(scan_msg.angle_min + (len(decimated_ranges) - 1) * new_increment)

    scan_msg.ranges = decimated_ranges
    scan_msg.intensities = decimated_intensities
    scan_msg.angle_increment = new_increment
    scan_msg.angle_max = new_angle_max
    scan_msg.time_increment = float(scan_msg.time_increment * factor)
    return scan_msg


def load_and_prepare_records(input_bag: Path) -> Tuple[List[bytes], List[Tuple[int, int, str, object, bytes]]]:
    """
    Reads the source bag once into memory (safe for ~230 MiB filtered data),
    separates /tf_static, synthesizes /tf from odom_combined, and sorts all
    dynamic messages strictly by header.stamp.
    """
    if not input_bag.exists():
        raise FileNotFoundError(f"Input bag does not exist: {input_bag}")

    reader = rosbag2_py.SequentialReader()
    reader.open(
        rosbag2_py.StorageOptions(uri=str(input_bag), storage_id="sqlite3"),
        rosbag2_py.ConverterOptions(
            input_serialization_format="cdr",
            output_serialization_format="cdr",
        ),
    )

    topic_types: Dict[str, str] = {
        t.name: t.type for t in reader.get_all_topics_and_types()
    }
    missing = ALLOWED_INPUT_TOPICS - set(topic_types.keys())
    if missing:
        raise RuntimeError(f"Source bag missing expected topics: {sorted(missing)}")

    msg_classes = {name: get_message(topic_types[name]) for name in ALLOWED_INPUT_TOPICS}
    tf_msg_cls = get_message("tf2_msgs/msg/TFMessage")
    transform_stamped_cls = get_message("geometry_msgs/msg/TransformStamped")

    static_tf_serialized: List[bytes] = []
    # Tuple: (header_stamp_ns, topic_priority, topic_name, deserialized_msg_or_None, raw_bytes)
    dynamic_records: List[Tuple[int, int, str, object, bytes]] = []

    while reader.has_next():
        topic, raw_data, _ = reader.read_next()
        if topic not in ALLOWED_INPUT_TOPICS:
            continue

        if topic == "/tf_static":
            static_tf_serialized.append(raw_data)
            continue

        msg = deserialize_message(raw_data, msg_classes[topic])
        t_ns = stamp_to_ns(msg.header.stamp)

        if topic in ("/robot_a/odom_combined", "/robot_b/odom_combined"):
            tf_bytes = odom_to_tf_bytes(msg, tf_msg_cls, transform_stamped_cls)
            # Priority 0 ensures /tf is published immediately ahead of scans sharing an identical timestamp
            dynamic_records.append((t_ns, 0, "/tf", None, tf_bytes))
            dynamic_records.append((t_ns, 1, topic, None, raw_data))
        elif topic in ("/robot_a/scan_fixed", "/robot_b/scan_fixed"):
            dynamic_records.append((t_ns, 2, topic, msg, raw_data))

    del reader

    if not dynamic_records:
        raise RuntimeError("No dynamic messages found in source bag.")

    dynamic_records.sort(key=lambda item: (item[0], item[1], item[2]))
    return static_tf_serialized, dynamic_records


def write_resolution_bag(
    output_bag: Path,
    factor: int,
    static_tf_serialized: List[bytes],
    dynamic_records: List[Tuple[int, int, str, object, bytes]],
) -> None:
    if output_bag.exists():
        shutil.rmtree(output_bag)

    writer = rosbag2_py.SequentialWriter()
    writer.open(
        rosbag2_py.StorageOptions(uri=str(output_bag), storage_id="sqlite3"),
        rosbag2_py.ConverterOptions(
            input_serialization_format="cdr",
            output_serialization_format="cdr",
        ),
    )

    for topic_name, topic_type, qos_yaml in OUTPUT_TOPICS:
        writer.create_topic(
            rosbag2_py.TopicMetadata(
                name=topic_name,
                type=topic_type,
                serialization_format="cdr",
                offered_qos_profiles=qos_yaml,
            )
        )

    # Anchor /tf_static 10 ms before the earliest dynamic header.stamp so static transforms
    # are latched in tf2_ros before Robot A or Robot B's first scan arrives.
    first_dynamic_ns = dynamic_records[0][0]
    static_base_ns = first_dynamic_ns - 10_000_000

    for idx, raw_static in enumerate(static_tf_serialized):
        writer.write("/tf_static", raw_static, static_base_ns + idx)

    scan_count = 0
    for t_ns, _, topic, msg_obj, raw_bytes in dynamic_records:
        if topic in ("/robot_a/scan_fixed", "/robot_b/scan_fixed"):
            scan_count += 1
            if factor == 1:
                out_bytes = raw_bytes
            else:
                # Copy fields via serialization round-trip so cached msg_obj stays intact for next factor
                scan_copy = deserialize_message(raw_bytes, type(msg_obj))
                downsample_laserscan(scan_copy, factor)
                out_bytes = serialize_message(scan_copy)
            writer.write(topic, out_bytes, t_ns)
        else:
            writer.write(topic, raw_bytes, t_ns)

    # Closing SequentialWriter flushes SQLite transactions and writes metadata.yaml automatically
    del writer
    samples = 1440 // factor
    print(
        f"[OK] {output_bag.name}: {samples} samples/rev (factor={factor}), "
        f"scans={scan_count}, total_msgs={len(static_tf_serialized) + len(dynamic_records)}"
    )


def main():
    parser = argparse.ArgumentParser(
        description="Generate 1440-, 720-, and 360-sample synchronized ROS 2 experiment bags."
    )
    parser.add_argument(
        "--source-bag",
        type=Path,
        default=Path("/mnt/c/Users/HP/Documents/rosbot-dual-slam/datasets/nov26/dual_slam_combined_20261126"),
        help="Path to the original November 26 rosbag directory (read-only).",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("/mnt/c/Users/HP/Documents/rosbot-dual-slam/experiments/nov26_resolution/bags"),
        help="Directory where exp_1440, exp_720, and exp_360 bags will be written.",
    )
    parser.add_argument(
        "--factors",
        type=int,
        nargs="+",
        default=[1, 2, 4],
        choices=[1, 2, 4],
        help="Decimation factors to build (1=1440, 2=720, 4=360).",
    )
    args = parser.parse_args()

    args.output_dir.mkdir(parents=True, exist_ok=True)
    print(f"Reading source dataset (read-only): {args.source_bag}")
    static_tfs, records = load_and_prepare_records(args.source_bag)
    print(f"Loaded {len(static_tfs)} /tf_static messages and {len(records)} dynamic records.")

    for factor in args.factors:
        samples = 1440 // factor
        out_path = args.output_dir / f"exp_{samples}"
        write_resolution_bag(out_path, factor, static_tfs, records)


if __name__ == "__main__":
    main()
