#!/usr/bin/env python3
"""Top-level benchmark runner using the embedded `labscriptai-ot/` harness as entry."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path
from typing import List

ROOT = Path(__file__).resolve().parents[1]
HARNESS_DIR = ROOT / "labscriptai-ot"
TASKS_DIR = ROOT / "tasks"
BASE_IMAGE = "sciot-bench-base:0.4.0"


def verify_embedded_harness() -> None:
    required = [
        HARNESS_DIR / "AGENTS.md",
        HARNESS_DIR / "servers" / "opentrons-mcp" / "index.js",
        HARNESS_DIR / "skills" / "opentrons-experiment-run" / "SKILL.md",
        HARNESS_DIR / "skills" / "opentrons-protocol-author" / "SKILL.md",
        HARNESS_DIR / "skills" / "opentrons-protocol-verify" / "SKILL.md",
        HARNESS_DIR / "policy" / "workflows.md",
    ]
    missing = [str(p.relative_to(ROOT)) for p in required if not p.is_file()]
    if missing:
        raise RuntimeError(f"Embedded labscriptai-ot harness incomplete; missing: {missing}")


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run SciOT-Bench with embedded labscriptai-ot as the unmodified agent harness."
    )
    parser.add_argument("--agent", "-a", default="codex", help="Agent to run (oracle, nop, codex, claude-code, etc.)")
    parser.add_argument("--model", "-m", default="openai/gpt-6.2-astra", help="Model identifier for LLM agents")
    parser.add_argument("--reasoning-effort", default="high", help="Reasoning effort for Codex/reasoning models")
    parser.add_argument("--concurrency", "-n", type=int, default=4, help="Parallel container trials")
    parser.add_argument("--job-name", default=None, help="Optional job output directory name under jobs/")
    parser.add_argument("--rebuild-base", action="store_true", help="Rebuild sciot-bench-base:0.4.0 Docker image first")
    parser.add_argument("--task", default=None, help="Optional single task directory name under tasks/")
    args = parser.parse_args(argv)

    verify_embedded_harness()

    if args.rebuild_base:
        subprocess.run(
            ["docker", "build", "-t", BASE_IMAGE, "-f", "docker/Dockerfile.base", "."],
            cwd=str(ROOT),
            check=True,
        )

    if not TASKS_DIR.is_dir() or not any(TASKS_DIR.iterdir()):
        subprocess.run([sys.executable, "scripts/build_tasks.py"], cwd=str(ROOT), check=True)

    target_path = str(TASKS_DIR / args.task) if args.task else str(TASKS_DIR)
    cmd = [
        "harbor",
        "run",
        "-p",
        target_path,
        "-a",
        args.agent,
        "-e",
        "docker",
        "-n",
        str(args.concurrency),
        "--force-build",
        "--jobs-dir",
        str(ROOT / "jobs"),
        "-y",
    ]
    if args.job_name:
        cmd.extend(["--job-name", args.job_name])

    env = dict(os.environ)
    if args.agent not in ("oracle", "nop"):
        cmd.extend(["-m", args.model])
        if args.agent == "codex":
            cmd.extend(["--ak", f"reasoning_effort={args.reasoning_effort}"])
            if env.get("CODEX_FORCE_AUTH_JSON") or (Path.home() / ".codex" / "auth.json").is_file():
                env["CODEX_FORCE_AUTH_JSON"] = "true"
                cmd.extend(
                    [
                        "--ae",
                        "CODEX_FORCE_AUTH_JSON=true",
                        "--allow-agent-host",
                        "chatgpt.com",
                        "--allow-agent-host",
                        "api.openai.com",
                        "--allow-agent-host",
                        "auth.openai.com",
                    ]
                )

    print("Running SciOT-Bench via embedded labscriptai-ot harness:", " ".join(cmd), flush=True)
    return subprocess.call(cmd, cwd=str(ROOT), env=env)


if __name__ == "__main__":
    raise SystemExit(main())
