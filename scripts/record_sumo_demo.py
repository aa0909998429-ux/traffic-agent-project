from __future__ import annotations

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
LOCAL_PACKAGES = ROOT / ".tools" / "python_packages"
sys.path.insert(0, str(LOCAL_PACKAGES))


def find_sumo_home() -> Path:
    candidates: list[Path] = []
    if os.environ.get("SUMO_HOME"):
        candidates.append(Path(os.environ["SUMO_HOME"]))
    candidates.append(ROOT / ".tools" / "sumo-win64-1.28.0")
    for candidate in candidates:
        if (candidate / "bin" / "sumo-gui.exe").exists() and (candidate / "tools").exists():
            return candidate
    raise FileNotFoundError("找不到 sumo-gui.exe，請設定 SUMO_HOME 或安裝專案可攜版 SUMO。")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Record a SUMO multi-agent demo video")
    parser.add_argument("--steps", type=int, default=300)
    parser.add_argument("--fps", type=int, default=10)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument(
        "--scenario",
        choices=("normal", "peak", "incident", "left_turn", "rain", "event"),
        default="left_turn",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "artifacts" / "multi_agent_sumo_demo.mp4",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    sumo_home = find_sumo_home()
    os.environ["SUMO_HOME"] = str(sumo_home)
    sys.path.insert(0, str(sumo_home / "tools"))

    import imageio_ffmpeg
    import traci

    from traffic_agents.controllers import MultiAgentController
    from traffic_agents.sumo_simulator import (
        SUMO_SCENARIOS,
        SumoSimulationConfig,
        SumoTrafficSimulator,
    )

    frames_dir = ROOT / ".tools" / "demo_frames"
    if frames_dir.exists():
        shutil.rmtree(frames_dir)
    frames_dir.mkdir(parents=True)
    view_id: str | None = None

    def capture_frame(traci_module, step: int) -> None:
        nonlocal view_id
        if view_id is None:
            view_ids = traci_module.gui.getIDList()
            if not view_ids:
                raise RuntimeError("SUMO-GUI did not expose a view for recording")
            view_id = view_ids[0]
            traci_module.gui.setBoundary(view_id, -20.0, -20.0, 420.0, 420.0)
        frame_path = frames_dir / f"frame_{step:05d}.png"
        traci_module.gui.screenshot(view_id, str(frame_path), width=960, height=720)

    simulator = SumoTrafficSimulator(
        traci=traci,
        sumo_binary=sumo_home / "bin" / "sumo-gui.exe",
        config_path=ROOT / "sumo" / "four_intersections.sumocfg",
        scenario=SUMO_SCENARIOS[args.scenario],
        seed=args.seed,
        config=SumoSimulationConfig(steps=args.steps),
        on_step=capture_frame,
    )
    metrics = simulator.run(MultiAgentController())

    args.output.parent.mkdir(parents=True, exist_ok=True)
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    command = [
        ffmpeg,
        "-y",
        "-loglevel",
        "warning",
        "-framerate",
        str(args.fps),
        "-i",
        str(frames_dir / "frame_%05d.png"),
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-crf",
        "20",
        "-pix_fmt",
        "yuv420p",
        str(args.output),
    ]
    subprocess.run(command, check=True)
    print(f"video: {args.output.resolve()}")
    print(
        f"scenario={args.scenario} wait={metrics.average_wait_per_step:.2f} "
        f"throughput={metrics.throughput_ratio:.3f} switches={metrics.phase_switches}"
    )


if __name__ == "__main__":
    main()
