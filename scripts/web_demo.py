from __future__ import annotations

import argparse
import csv
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
from urllib.parse import urlparse
import webbrowser


ROOT = Path(__file__).resolve().parents[1]
WEB_ROOT = ROOT / "web"
FINAL_RESULTS = ROOT / "results" / "final_sumo_results.csv"
DEMO_VIDEO = ROOT / "deliverables" / "AI智慧交通_多代理人_DEMO.mp4"
CONTROLLERS = {"fixed_time", "single_agent", "multi_agent"}
SCENARIOS = {"normal", "peak", "incident", "left_turn"}


def aggregate_results(csv_path: Path = FINAL_RESULTS) -> dict[str, object]:
    rows: list[dict[str, str]] = []
    with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
        rows.extend(csv.DictReader(handle))

    grouped: dict[tuple[str, str], list[dict[str, str]]] = {}
    for row in rows:
        grouped.setdefault((row["scenario"], row["controller"]), []).append(row)

    result: dict[str, dict[str, dict[str, float]]] = {}
    for (scenario, controller), samples in grouped.items():
        result.setdefault(scenario, {})[controller] = {
            "average_queue": round(
                sum(float(item["average_wait_per_step"]) for item in samples) / len(samples), 2
            ),
            "throughput": round(
                sum(float(item["throughput_ratio"]) for item in samples) / len(samples), 3
            ),
            "max_queue": round(
                sum(float(item["max_queue"]) for item in samples) / len(samples), 1
            ),
            "phase_switches": round(
                sum(float(item["phase_switches"]) for item in samples) / len(samples), 1
            ),
        }
    return {"runs": len(rows), "scenarios": result}


def run_sumo(controller: str, scenario: str, steps: int) -> dict[str, object]:
    if controller not in CONTROLLERS or scenario not in SCENARIOS:
        raise ValueError("unsupported controller or scenario")
    steps = max(60, min(600, steps))
    with tempfile.TemporaryDirectory(prefix="traffic-web-") as temp_dir:
        output_path = Path(temp_dir) / "result.csv"
        command = [
            sys.executable,
            str(ROOT / "scripts" / "run_sumo_experiment.py"),
            "--steps",
            str(steps),
            "--seeds",
            "1",
            "--scenarios",
            scenario,
            "--controllers",
            controller,
            "--output",
            str(output_path),
        ]
        completed = subprocess.run(
            command,
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=90,
            check=True,
        )
        with output_path.open("r", encoding="utf-8-sig", newline="") as handle:
            row = next(csv.DictReader(handle))
    return {
        "controller": controller,
        "scenario": scenario,
        "steps": int(row["steps"]),
        "arrived": int(row["arrived"]),
        "departed": int(row["departed"]),
        "average_queue": float(row["average_wait_per_step"]),
        "max_queue": int(row["max_queue"]),
        "throughput": float(row["throughput_ratio"]),
        "phase_switches": int(row["phase_switches"]),
        "log": completed.stdout.strip().splitlines()[-2:],
    }


class DemoHandler(BaseHTTPRequestHandler):
    server_version = "TrafficAgentDemo/1.0"

    def _send_bytes(self, payload: bytes, content_type: str, status: HTTPStatus = HTTPStatus.OK) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)

    def _send_json(self, data: object, status: HTTPStatus = HTTPStatus.OK) -> None:
        self._send_bytes(
            json.dumps(data, ensure_ascii=False).encode("utf-8"),
            "application/json; charset=utf-8",
            status,
        )

    def do_GET(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        if path in {"/", "/index.html"}:
            self._send_bytes((WEB_ROOT / "index.html").read_bytes(), "text/html; charset=utf-8")
            return
        if path == "/api/summary":
            self._send_json(aggregate_results())
            return
        if path == "/media/demo.mp4":
            if not DEMO_VIDEO.exists():
                self._send_json({"error": "demo video not found"}, HTTPStatus.NOT_FOUND)
                return
            self._send_bytes(DEMO_VIDEO.read_bytes(), "video/mp4")
            return
        self._send_json({"error": "not found"}, HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:  # noqa: N802
        if urlparse(self.path).path != "/api/run":
            self._send_json({"error": "not found"}, HTTPStatus.NOT_FOUND)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            payload = json.loads(self.rfile.read(length) or b"{}")
            result = run_sumo(
                str(payload.get("controller", "multi_agent")),
                str(payload.get("scenario", "left_turn")),
                int(payload.get("steps", 180)),
            )
        except (ValueError, subprocess.SubprocessError, OSError) as error:
            self._send_json({"error": str(error)}, HTTPStatus.BAD_REQUEST)
            return
        self._send_json(result)

    def log_message(self, format_string: str, *args: object) -> None:
        print(f"[web] {self.address_string()} {format_string % args}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Launch the browser-based traffic-agent demo")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--open-browser", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    server = ThreadingHTTPServer((args.host, args.port), DemoHandler)
    url = f"http://{args.host}:{args.port}"
    print(f"Traffic Agent web demo: {url}")
    print("Press Ctrl+C to stop.")
    if args.open_browser:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
