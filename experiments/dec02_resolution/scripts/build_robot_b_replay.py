#!/usr/bin/env python3

import sqlite3
from pathlib import Path

import rosbag2_py
from rclpy.serialization import deserialize_message, serialize_message
from sensor_msgs.msg import LaserScan
from nav_msgs.msg import Odometry
from tf2_msgs.msg import TFMessage
from geometry_msgs.msg import TransformStamped

SOURCE = Path(
    "datasets/dec02/dual_slam_low_overlap_20261202_run05/"
    "dual_slam_low_overlap_20261202_run05_0.db3"
)

OUTPUT = Path(
    "experiments/dec02_resolution/bags/"
    "robot_b_timestamp_corrected"
)

if OUTPUT.exists():
    raise RuntimeError(
        f"Output already exists: {OUTPUT}. "
        "Refusing to overwrite an experiment."
    )

database = sqlite3.connect(f"file:{SOURCE}?mode=ro", uri=True)

topic_metadata = {
    row[0]: {
        "id": row[1],
        "type": row[2],
        "qos": row[3],
    }
    for row in database.execute(
        "SELECT name, id, type, offered_qos_profiles FROM topics"
    )
}

def message_timestamp(header):
    return (
        header.stamp.sec * 1_000_000_000
        + header.stamp.nanosec
    )

events = []

for topic_name, message_type in [
    ("/robot_b/scan_fixed", LaserScan),
    ("/robot_b/odom_combined", Odometry),
]:
    topic_id = topic_metadata[topic_name]["id"]

    for (raw_data,) in database.execute(
        "SELECT data FROM messages WHERE topic_id=?",
        (topic_id,)
    ):
        message = deserialize_message(raw_data, message_type)
        timestamp = message_timestamp(message.header)

        # Keep original sensor/odometry messages.
        events.append((timestamp, 1, topic_name, raw_data))

        if topic_name == "/robot_b/odom_combined":
            transform = TransformStamped()
            transform.header = message.header
            transform.child_frame_id = message.child_frame_id

            transform.transform.translation.x = message.pose.pose.position.x
            transform.transform.translation.y = message.pose.pose.position.y
            transform.transform.translation.z = message.pose.pose.position.z
            transform.transform.rotation = message.pose.pose.orientation

            tf_message = TFMessage()
            tf_message.transforms = [transform]

            # Publish TF before scans with matching timestamps.
            events.append((
                timestamp,
                0,
                "/tf",
                serialize_message(tf_message)
            ))

# Preserve the recorded static transform messages.
static_topic_id = topic_metadata["/tf_static"]["id"]
static_messages = database.execute(
    "SELECT data FROM messages WHERE topic_id=?",
    (static_topic_id,)
).fetchall()

first_timestamp = min(event[0] for event in events)

for (raw_data,) in static_messages:
    events.append((
        first_timestamp - 1_000_000_000,
        -1,
        "/tf_static",
        raw_data
    ))

database.close()

events.sort(key=lambda event: (event[0], event[1]))

writer = rosbag2_py.SequentialWriter()
writer.open(
    rosbag2_py.StorageOptions(
        uri=str(OUTPUT),
        storage_id="sqlite3"
    ),
    rosbag2_py.ConverterOptions(
        input_serialization_format="cdr",
        output_serialization_format="cdr"
    )
)

for topic_name in [
    "/robot_b/scan_fixed",
    "/robot_b/odom_combined",
    "/tf",
    "/tf_static",
]:
    metadata = topic_metadata.get(topic_name, {})

    writer.create_topic(
        rosbag2_py.TopicMetadata(
            name=topic_name,
            type=metadata.get(
                "type",
                "tf2_msgs/msg/TFMessage"
            ),
            serialization_format="cdr",
            offered_qos_profiles=metadata.get("qos", "")
        )
    )

for timestamp, priority, topic_name, raw_data in events:
    writer.write(topic_name, raw_data, timestamp)

del writer

print("\nROBOT B REPLAY BAG CREATED")
print(f"Output: {OUTPUT}")
print(f"Total messages: {len(events):,}")
print(f"First playback timestamp: {events[0][0]}")
print(f"Last playback timestamp: {events[-1][0]}")
