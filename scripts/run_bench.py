#!/usr/bin/env python3
"""Top-level benchmark runner using the embedded `labscriptai-ot/` harness as entry."""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import List
from urllib.parse import urlparse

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
    parser.add_argument("--base-url", default=None, help="Optional OpenAI-Responses-compatible API base URL")
    parser.add_argument("--api-key-env", default=None, help="Environment variable holding the API key (e.g. OPENAI_API_KEY or HAPI_KEY)")
    parser.add_argument("--reasoning-effort", default="high", help="Reasoning effort for Codex/reasoning models")
    parser.add_argument("--concurrency", "-n", type=int, default=4, help="Parallel container trials")
    parser.add_argument("--job-name", default=None, help="Optional job output directory name under jobs/")
    parser.add_argument("--rebuild-base", action="store_true", help="Rebuild sciot-bench-base:0.4.0 Docker image first")
    parser.add_argument("--task", default=None, help="Optional single task directory name under tasks/")
    parser.add_argument("--bare", action="store_true", help="Run bare ablation without mounting labscriptai-ot skills, MCP, or policy")
    parser.add_argument("--dry-run", action="store_true", help="Validate benchmark configuration without running trials")
    args = parser.parse_args(argv)

    if not args.bare:
        verify_embedded_harness()

    if args.rebuild_base:
        subprocess.run(
            ["docker", "build", "-t", BASE_IMAGE, "-f", "docker/Dockerfile.base", "."],
            cwd=str(ROOT),
            check=True,
        )

    temp_bare_dir: Path | None = None
    if args.bare:
        if str(ROOT) not in sys.path:
            sys.path.insert(0, str(ROOT))
        from scripts.build_tasks import generate_all

        temp_bare_dir = Path(tempfile.mkdtemp(prefix="sciot-bare-tasks-"))
        generate_all(temp_bare_dir, bare=True)
        tasks_root = temp_bare_dir
    else:
        if not TASKS_DIR.is_dir() or not any(TASKS_DIR.iterdir()):
            subprocess.run([sys.executable, "scripts/build_tasks.py"], cwd=str(ROOT), check=True)
        tasks_root = TASKS_DIR

    target_path = str(tasks_root / args.task) if args.task else str(tasks_root)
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
    if args.dry_run:
        cmd.append("--dry-run")

    env = dict(os.environ)
    temp_config_path: Path | None = None
    try:
        if args.agent not in ("oracle", "nop"):
            model_arg = args.model
            if args.agent == "codex":
                cmd.extend(["--ak", "skip_install=true"])
                if args.reasoning_effort and args.reasoning_effort != "none":
                    cmd.extend(["--ak", f"reasoning_effort={args.reasoning_effort}"])

                is_non_openai_oauth = not args.model.startswith(("openai/gpt-", "gpt-"))
                resolved_base_url = (
                    args.base_url
                    or env.get("OPENAI_BASE_URL")
                    or (env.get("HAPI_URL") if is_non_openai_oauth else None)
                )
                key_env_name = args.api_key_env or (
                    "OPENAI_API_KEY" if env.get("OPENAI_API_KEY") else ("HAPI_KEY" if env.get("HAPI_KEY") else None)
                )

                if resolved_base_url and key_env_name and env.get(key_env_name):
                    # Normalize bare or provider-prefixed model names to openai/<id>
                    # so Harbor strips the provider prefix and passes bare <id> to codex CLI.
                    bare_model = args.model.split("/", 1)[1] if "/" in args.model else args.model
                    model_arg = f"openai/{bare_model}"
                    env.pop("CODEX_FORCE_AUTH_JSON", None)
                    env.pop("CODEX_AUTH_JSON_PATH", None)
                    env["OPENAI_API_KEY"] = env[key_env_name]
                    env["OPENAI_BASE_URL"] = resolved_base_url
                    host = urlparse(resolved_base_url).hostname
                    with tempfile.NamedTemporaryFile(
                        mode="w", suffix=".toml", prefix="sciot-codex-", delete=False, encoding="utf-8"
                    ) as tf:
                        tf.write(
                            'model_provider = "custom"\n'
                            "model_context_window = 128000\n\n"
                            "[model_providers.custom]\n"
                            'name = "CustomResponsesAPI"\n'
                            f'base_url = "{resolved_base_url}"\n'
                            'env_key = "OPENAI_API_KEY"\n'
                            'wire_api = "responses"\n'
                        )
                        temp_config_path = Path(tf.name)
                    cmd.extend(
                        [
                            "--base-url",
                            resolved_base_url,
                            "--ak",
                            f"config={temp_config_path}",
                        ]
                    )
                    if host:
                        cmd.extend(["--allow-agent-host", host])
                elif env.get("CODEX_FORCE_AUTH_JSON") or (Path.home() / ".codex" / "auth.json").is_file():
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
            cmd.extend(["-m", model_arg])

        print("Running SciOT-Bench via embedded labscriptai-ot harness:", " ".join(cmd), flush=True)
        return subprocess.call(cmd, cwd=str(ROOT), env=env)
    finally:
        if temp_config_path and temp_config_path.exists():
            temp_config_path.unlink(missing_ok=True)
        if temp_bare_dir and temp_bare_dir.exists():
            shutil.rmtree(temp_bare_dir, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
