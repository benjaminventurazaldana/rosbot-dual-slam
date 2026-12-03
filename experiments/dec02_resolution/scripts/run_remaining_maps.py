#!/usr/bin/env python3

import os
import signal
import subprocess
import time
from pathlib import Path

ROOT = Path("experiments/dec02_resolution")
BAGS = ROOT / "bags"
CONFIGS = ROOT / "configs"
MAPS = ROOT / "maps"
LOGS = ROOT / "results" / "replay_logs"

MAPS.mkdir(parents=True, exist_ok=True)
LOGS.mkdir(parents=True, exist_ok=True)

EXPERIMENTS = [
    ("robot_a", 1440),
    ("robot_a", 720),
    ("robot_a", 360),
    ("robot_b", 1440),
    ("robot_b", 720),
    ("robot_b", 360),
]

print("Starting all six SLAM experiments.", flush=True)

for robot, samples in EXPERIMENTS:
    experiment_name = f"{robot}_{samples}"
    output_map = MAPS / f"{experiment_name}_final"

    pgm_exists = output_map.with_suffix(".pgm").is_file()
    yaml_exists = output_map.with_suffix(".yaml").is_file()
    if pgm_exists != yaml_exists:
        raise RuntimeError(f"Incomplete map pair: {output_map}; move it aside before retrying")
    if pgm_exists and yaml_exists:
        print(f"SKIPPING {experiment_name}: map already exists", flush=True)
        continue

    bag_name = (
        f"{robot}_timestamp_corrected"
        if samples == 1440
        else experiment_name
    )

    bag_path = BAGS / bag_name
    config_path = CONFIGS / f"{robot}_baseline.yaml"

    if not bag_path.is_dir() or not config_path.is_file():
        raise RuntimeError(f"Missing input for {experiment_name}")

    print(f"\nSTARTING {experiment_name}", flush=True)

    with open(LOGS / f"{experiment_name}.log", "w") as log:
        slam = subprocess.Popen(
            [
                "ros2", "run", "slam_toolbox",
                "async_slam_toolbox_node",
                "--ros-args",
                "-r", "__node:=slam_toolbox",
                "-r", f"__ns:=/{robot}",
                "--params-file", str(config_path),
            ],
            stdout=log,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )

        try:
            time.sleep(5)

            if slam.poll() is not None:
                raise RuntimeError("SLAM Toolbox exited during startup")

            playback = subprocess.run(
                [
                    "ros2", "bag", "play",
                    str(bag_path),
                    "--clock", "100",
                    "--rate", "0.5",
                    "--delay", "5",
                ],
                stdout=log,
                stderr=subprocess.STDOUT,
            )

            if playback.returncode != 0:
                raise RuntimeError(
                    f"Playback failed: {playback.returncode}"
                )

            if slam.poll() is not None:
                raise RuntimeError(f"SLAM exited during playback: {experiment_name}")

            print(f"PLAYBACK FINISHED: {experiment_name}", flush=True)

            time.sleep(8)

            saved = subprocess.run(
                [
                    "ros2", "run", "nav2_map_server",
                    "map_saver_cli",
                    "-f", str(output_map),
                    "--ros-args",
                    "-p", "map_subscribe_transient_local:=true",
                ],
                stdout=log,
                stderr=subprocess.STDOUT,
                timeout=45,
            )

            if saved.returncode != 0:
                raise RuntimeError("Map saver returned an error")

            if not output_map.with_suffix(".pgm").exists():
                raise RuntimeError("Map PGM was not created")

            if not output_map.with_suffix(".yaml").exists():
                raise RuntimeError("Map YAML was not created")

            print(f"MAP SAVED: {experiment_name}", flush=True)

        finally:
            if slam.poll() is None:
                os.killpg(slam.pid, signal.SIGINT)
                try:
                    slam.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    os.killpg(slam.pid, signal.SIGKILL)
                    slam.wait()

        time.sleep(5)

print("\nALL SIX MAPS SAVED", flush=True)
