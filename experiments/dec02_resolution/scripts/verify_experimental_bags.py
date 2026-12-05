import sqlite3
import hashlib
import numpy as np
from pathlib import Path
from collections import Counter
from rosbags.typesys import Stores, get_typestore

source_path = Path(
    "datasets/dec02/dual_slam_low_overlap_20261202_run05/"
    "dual_slam_low_overlap_20261202_run05_0.db3"
)

bags_directory = Path("experiments/dec02_resolution/bags")
typestore = get_typestore(Stores.ROS2_HUMBLE)

def open_database(path):
    return sqlite3.connect(
        path.resolve().as_uri() + "?mode=ro",
        uri=True
    )

def read_messages(connection, topic):
    return connection.execute("""
        SELECT messages.timestamp, messages.data
        FROM messages
        JOIN topics ON messages.topic_id = topics.id
        WHERE topics.name = ?
        ORDER BY messages.timestamp, messages.id
    """, (topic,)).fetchall()

def payload_counts(records):
    return Counter(
        hashlib.sha256(data).hexdigest()
        for _, data in records
    )

def decode_scan(data):
    return typestore.deserialize_cdr(
        data, "sensor_msgs/msg/LaserScan"
    )

def scan_timestamp(scan):
    return (
        scan.header.stamp.sec * 1000000000
        + scan.header.stamp.nanosec
    )

def scan_signature(scan, factor=1):
    ranges = np.asarray(scan.ranges)[::factor]
    return (
        scan_timestamp(scan),
        scan.header.frame_id,
        len(ranges),
        hashlib.sha256(ranges.tobytes()).hexdigest()
    )

original = open_database(source_path)
all_passed = True

for robot in ["robot_a", "robot_b"]:

    print("\n" + "=" * 65)
    print(robot.upper())

    scan_topic = f"/{robot}/scan_fixed"
    odom_topic = f"/{robot}/odom_combined"

    original_scans = read_messages(original, scan_topic)
    original_odometry = read_messages(original, odom_topic)

    baseline_name = f"{robot}_timestamp_corrected"
    baseline_path = (
        bags_directory / baseline_name /
        f"{baseline_name}_0.db3"
    )

    with open_database(baseline_path) as baseline:

        baseline_scans = read_messages(baseline, scan_topic)
        baseline_odometry = read_messages(baseline, odom_topic)

        scans_match = (
            payload_counts(original_scans)
            == payload_counts(baseline_scans)
        )

        odometry_matches = (
            payload_counts(original_odometry)
            == payload_counts(baseline_odometry)
        )

        print(f"Original normalized scans: {len(original_scans):,}")
        print(f"Baseline scans: {len(baseline_scans):,}")
        print(f"Original odometry: {len(original_odometry):,}")
        print(f"Baseline odometry: {len(baseline_odometry):,}")

        print(f"Baseline scan payloads identical: {scans_match}")
        print(f"Baseline odometry identical: {odometry_matches}")

        all_passed &= scans_match and odometry_matches and bool(original_scans) and bool(original_odometry)

        decoded_baseline = [
            decode_scan(data)
            for _, data in baseline_scans
        ]

        for samples, factor in [(720, 2), (360, 4)]:

            bag_name = f"{robot}_{samples}"
            bag_path = (
                bags_directory / bag_name /
                f"{bag_name}_0.db3"
            )

            with open_database(bag_path) as reduced:

                reduced_scans = read_messages(
                    reduced, scan_topic
                )

                reduced_odometry = read_messages(
                    reduced, odom_topic
                )

                expected = Counter(
                    scan_signature(scan, factor)
                    for scan in decoded_baseline
                )

                actual = Counter(
                    scan_signature(decode_scan(data))
                    for _, data in reduced_scans
                )

                measurements_match = expected == actual

                odometry_matches = (
                    payload_counts(baseline_odometry)
                    == payload_counts(reduced_odometry)
                )

                missing_scans = sum(
                    (expected - actual).values()
                )

                unexpected_scans = sum(
                    (actual - expected).values()
                )

                print(f"\nConfiguration: {samples} samples")
                print(f"Expected scans: {len(baseline_scans):,}")
                print(f"Actual scans: {len(reduced_scans):,}")
                print(f"Missing or mismatched scans: {missing_scans}")
                print(f"Unexpected scans: {unexpected_scans}")
                print(f"Range measurements and headers match: {measurements_match}")
                print(f"Odometry identical: {odometry_matches}")

                passed = measurements_match and odometry_matches
                all_passed &= passed

                print(f"VERIFICATION: {'PASS' if passed else 'FAIL'}")

original.close()

print("\n" + "=" * 65)
print("FINAL DATA LINEAGE VERIFICATION")
print("PASS" if all_passed else "FAIL")

raise SystemExit(0 if all_passed else 1)
