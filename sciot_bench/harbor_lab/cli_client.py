"""Agent-facing CLI (`lab-cli`) inside the Harbor `main` container."""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List


def _candidate_base_urls() -> List[str]:
    explicit = os.environ.get("LAB_BENCH_URL")
    if explicit:
        return [explicit.rstrip("/")]
    # Supports both Harbor egress-sidecar shared netns (127.0.0.1) and standard Compose bridge (lab-bench)
    return ["http://127.0.0.1:8000", "http://lab-bench:8000"]


def _request(method: str, path: str, payload: Dict[str, Any] | None = None, timeout: float = 90.0) -> Dict[str, Any]:
    last_err: Exception | None = None
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Content-Type": "application/json"} if data is not None else {}

    for base in _candidate_base_urls():
        url = f"{base}{path}"
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as http_err:
            raw = http_err.read().decode("utf-8", errors="replace")
            try:
                return json.loads(raw)
            except Exception:
                raise RuntimeError(f"HTTP {http_err.code} from {url}: {raw}") from http_err
        except urllib.error.URLError as url_err:
            last_err = url_err
            continue
    raise RuntimeError(f"Cannot reach lab-bench sidecar ({_candidate_base_urls()}): {last_err}")


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="lab-cli",
        description="Submit Opentrons protocols to the OT-2 deck & plate reader and finalize results.",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("status", help="Show remaining rounds, tip budget, hardware slots, and source tube volumes")

    run_p = sub.add_parser("run-round", help="Execute an Opentrons protocol.py on the persistent deck")
    run_p.add_argument("protocol", type=Path, help="Path to Opentrons Python protocol file")
    run_p.add_argument("--read-slot", type=str, default=None, help="Optional deck slot to measure in the plate reader / EIS")
    run_p.add_argument(
        "--channels",
        type=str,
        default=None,
        help="Optional comma-separated optical channels to acquire on multimode reader (e.g. abs_595_nm or fl_280_340_rfu,abs_280_nm)",
    )
    run_p.add_argument("--out-csv", type=Path, default=None, help="Optional file path to save the readout CSV")
    run_p.add_argument("--out-json", type=Path, default=None, help="Optional file path to save the full round JSON response")
    run_p.add_argument(
        "--clear-read-plate",
        action="store_true",
        help="Replace the optical assay plate with a fresh clean plate after reading (if supported by task)",
    )

    fin_p = sub.add_parser("finalize", help="Submit final product well map or determined scientific parameters")
    grp = fin_p.add_mutually_exclusive_group(required=True)
    grp.add_argument("--json", dest="json_str", help="Inline JSON submission object")
    grp.add_argument("--file", dest="json_file", type=Path, help="Path to JSON submission file")

    args = parser.parse_args(argv)

    if args.cmd == "status":
        res = _request("GET", "/deck")
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0

    if args.cmd == "run-round":
        if not args.protocol.is_file():
            print(f"Error: protocol file not found: {args.protocol}", file=sys.stderr)
            return 2
        code = args.protocol.read_text(encoding="utf-8")
        req_channels = (
            [c.strip() for c in args.channels.split(",") if c.strip()]
            if args.channels
            else None
        )
        res = _request(
            "POST",
            "/run_round",
            {
                "protocol_code": code,
                "read_slot": args.read_slot,
                "channels": req_channels,
                "clear_read_slot_after": bool(args.clear_read_plate),
            },
        )
        if args.out_json is not None:
            args.out_json.parent.mkdir(parents=True, exist_ok=True)
            args.out_json.write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        if not res.get("ok"):
            print(json.dumps(res, indent=2, ensure_ascii=False), file=sys.stderr)
            return 1
        readout = res.get("readout")
        if readout and args.out_csv is not None:
            args.out_csv.parent.mkdir(parents=True, exist_ok=True)
            args.out_csv.write_text(readout.get("csv", ""), encoding="utf-8")
        summary = {k: v for k, v in res.items() if k != "readout"}
        print(json.dumps(summary, indent=2, ensure_ascii=False))
        if readout:
            print("\n--- PLATE READER CSV (slot " + str(readout.get("slot")) + ") ---")
            print(readout.get("csv", "").rstrip())
            if readout.get("volume_warnings"):
                print("\nWarnings:", readout["volume_warnings"])
        return 0

    if args.cmd == "finalize":
        raw = args.json_str if args.json_str is not None else args.json_file.read_text(encoding="utf-8")
        submission = json.loads(raw)
        res = _request("POST", "/finalize", {"submission": submission})
        # Also mirror into /artifacts/submission.json if writable inside Harbor container
        art_dir = Path(os.environ.get("HARBOR_ARTIFACTS_DIR", "/artifacts"))
        try:
            if art_dir.is_dir():
                (art_dir / "submission.json").write_text(
                    json.dumps(submission, indent=2, ensure_ascii=False) + "\n",
                    encoding="utf-8",
                )
        except OSError:
            pass
        if not res.get("ok"):
            print(json.dumps(res, indent=2, ensure_ascii=False), file=sys.stderr)
            return 1
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
