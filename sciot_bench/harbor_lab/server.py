"""Isolated HTTP server (`sciot-lab-server`) and evidence collector (`sciot-lab-collect`) for `lab-bench` sidecar."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict

from .deck_session import PersistentLabSession


class _LabBenchHandler(BaseHTTPRequestHandler):
    session: PersistentLabSession
    lock: threading.Lock

    def log_message(self, fmt: str, *args: Any) -> None:
        # Keep sidecar logs concise
        return

    def _send_json(self, status: int, payload: Dict[str, Any]) -> None:
        body = (json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> Dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length) if length > 0 else b"{}"
        data = json.loads(raw.decode("utf-8"))
        if not isinstance(data, dict):
            raise ValueError("Expected JSON object body")
        return data

    def do_GET(self) -> None:
        if self.path == "/health":
            self._send_json(200, {"status": "healthy", "task_id": self.session.task_id})
            return
        if self.path == "/deck":
            with self.lock:
                self._send_json(200, self.session.public_deck_status())
            return
        self._send_json(404, {"ok": False, "error": "not_found"})

    def do_POST(self) -> None:
        try:
            body = self._read_json()
        except Exception as exc:
            self._send_json(400, {"ok": False, "error": "invalid_json", "message": str(exc)})
            return

        if self.path == "/run_round":
            protocol_code = str(body.get("protocol_code", ""))
            read_slot = body.get("read_slot")
            raw_channels = body.get("channels")
            req_channels = [str(c) for c in raw_channels] if isinstance(raw_channels, list) else None
            clear_after = bool(body.get("clear_read_slot_after", False))
            with self.lock:
                res = self.session.run_round(
                    protocol_code,
                    read_slot=str(read_slot) if read_slot is not None else None,
                    requested_channels=req_channels,
                    clear_read_slot_after=clear_after,
                )
            self._send_json(200 if res.get("ok") else 400, res)
            return

        if self.path == "/finalize":
            submission = body.get("submission", body)
            with self.lock:
                res = self.session.finalize(submission)
            self._send_json(200 if res.get("ok") else 400, res)
            return

        self._send_json(404, {"ok": False, "error": "not_found"})


def serve_main() -> None:
    parser = argparse.ArgumentParser(description="SciOT-Bench isolated lab-bench sidecar server")
    parser.add_argument(
        "--scenario",
        type=Path,
        default=Path(os.environ.get("LAB_BENCH_SCENARIO", "/etc/lab-bench/scenario.json")),
    )
    parser.add_argument(
        "--state-dir",
        type=Path,
        default=Path(os.environ.get("LAB_BENCH_STATE_DIR", "/var/lib/lab-bench/state")),
    )
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=int(os.environ.get("LAB_BENCH_PORT", "8000")))
    args = parser.parse_args()

    scenario = json.loads(args.scenario.read_text(encoding="utf-8"))
    session = PersistentLabSession(scenario, state_dir=args.state_dir)

    handler_cls = type(
        "BoundLabBenchHandler",
        (_LabBenchHandler,),
        {"session": session, "lock": threading.Lock()},
    )
    httpd = ThreadingHTTPServer((args.host, args.port), handler_cls)
    print(f"sciot-lab-server listening on {args.host}:{args.port} for {session.task_id}", flush=True)
    httpd.serve_forever()


def collect_main() -> None:
    """Snapshot sidecar ledger into `/var/lib/lab-bench/evidence` after Harbor stops `main`."""
    parser = argparse.ArgumentParser(description="Collect sidecar state for Harbor separate verifier")
    parser.add_argument(
        "--state-dir",
        type=Path,
        default=Path(os.environ.get("LAB_BENCH_STATE_DIR", "/var/lib/lab-bench/state")),
    )
    parser.add_argument(
        "target_dir",
        nargs="?",
        type=Path,
        default=Path("/var/lib/lab-bench/evidence"),
    )
    args = parser.parse_args()
    args.target_dir.mkdir(parents=True, exist_ok=True)
    ledger_src = args.state_dir / "ledger.json"
    if ledger_src.is_file():
        shutil.copy2(ledger_src, args.target_dir / "ledger.json")
    else:
        (args.target_dir / "ledger.json").write_text(
            json.dumps({"finalized": False, "round_count": 0, "rounds": [], "final_wells": {}}) + "\n",
            encoding="utf-8",
        )


if __name__ == "__main__":
    serve_main()
