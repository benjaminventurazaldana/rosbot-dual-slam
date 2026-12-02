#!/usr/bin/env python3

import sqlite3
from collections import Counter
from pathlib import Path

from rclpy.serialization import deserialize_message, serialize_message
from nav_msgs.msg import Odometry
from geometry_msgs.msg import TransformStamped
from tf2_msgs.msg import TFMessage

BASE_DIRECTORY = Path("experiments/nov26_resolution/bags")
INPUT_DATABASE = BASE_DIRECTORY / "baseline_inputs/baseline_inputs_0.db3"
OUTPUT_DIRECTORY = BASE_DIRECTORY / "baseline_with_tf"
OUTPUT_DATABASE = OUTPUT_DIRECTORY / "baseline_with_tf_0.db3"

OUTPUT_DIRECTORY.mkdir(parents=True, exist_ok=True)

if OUTPUT_DATABASE.exists():
    raise FileExistsError(
        f"Output already exists: {OUTPUT_DATABASE}. "
        "Refusing to overwrite the existing experiment."
    )

source = sqlite3.connect(f"file:{INPUT_DATABASE}?mode=ro", uri=True)
destination = sqlite3.connect(OUTPUT_DATABASE)

source.backup(destination)

topics = dict(
    destination.execute("SELECT name, id FROM topics")
)

tf_topic_id = destination.execute(
    "SELECT COALESCE(MAX(id), 0) + 1 FROM topics"
).fetchone()[0]

destination.execute(
    """
    INSERT INTO topics
    (id, name, type, serialization_format, offered_qos_profiles)
    VALUES (?, ?, ?, ?, ?)
    """,
    (tf_topic_id, "/tf", "tf2_msgs/msg/TFMessage", "cdr", "")
)

counts = Counter()

for topic_name in (
    "/robot_a/odom_combined",
    "/robot_b/odom_combined",
):
    for timestamp, raw_data in source.execute(
        """
        SELECT timestamp, data
        FROM messages
        WHERE topic_id = ?
        ORDER BY timestamp
        """,
        (topics[topic_name],)
    ):
        odometry = deserialize_message(raw_data, Odometry)

        transform = TransformStamped()
        transform.header = odometry.header
        transform.child_frame_id = odometry.child_frame_id
        transform.transform.translation.x = odometry.pose.pose.position.x
        transform.transform.translation.y = odometry.pose.pose.position.y
        transform.transform.translation.z = odometry.pose.pose.position.z
        transform.transform.rotation = odometry.pose.pose.orientation

        tf_message = TFMessage()
        tf_message.transforms = [transform]

        destination.execute(
            """
            INSERT INTO messages (topic_id, timestamp, data)
            VALUES (?, ?, ?)
            """,
            (
                tf_topic_id,
                timestamp,
                serialize_message(tf_message)
            )
        )

        counts[topic_name] += 1

destination.commit()
destination.close()
source.close()

print("Reconstructed odometry transformations:")
for topic_name, count in counts.items():
    print(f"{topic_name}: {count:,}")
print(f"Output database: {OUTPUT_DATABASE}")
