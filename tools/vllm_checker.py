"""Check which configured models are being served, and print launch commands for the dead ones.

    python tools/vllm_checker.py                       # all configs/model/*.yaml
    python tools/vllm_checker.py configs/model/qwen3.8-27b-xhigh.yaml

Effort variants of the same model share one server (same port + served name),
so each server is checked and printed once. Exit code 1 if anything is down.
"""
from __future__ import annotations

import argparse
import json
import shlex
import sys
import urllib.request
from collections import defaultdict
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent


def served_models(host: str, port: int, timeout: float) -> list[str] | None:
    try:
        with urllib.request.urlopen(f"http://{host}:{port}/v1/models", timeout=timeout) as r:
            return [m["id"] for m in json.load(r)["data"]]
    except Exception:
        return None


def serve_command(cfg: dict) -> str:
    s = cfg.get("serve") or {}
    served = cfg.get("served_model_name") or cfg["hf_model"]
    cmd = ["vllm", "serve", cfg["hf_model"], "--served-model-name", served,
           "--host", "0.0.0.0", "--port", str(cfg["port"]),
           "--tensor-parallel-size", str(s.get("tensor_parallel_size", 1))]
    if s.get("max_model_len"):
        cmd += ["--max-model-len", str(s["max_model_len"])]
    if s.get("gpu_memory_utilization"):
        cmd += ["--gpu-memory-utilization", str(s["gpu_memory_utilization"])]
    if s.get("reasoning_parser"):
        cmd += ["--reasoning-parser", s["reasoning_parser"]]
    cmd += [str(a) for a in s.get("extra_args") or []]
    return shlex.join(cmd)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("configs", nargs="*", help="model YAMLs (default: configs/model/*.yaml)")
    ap.add_argument("--timeout", type=float, default=3.0, help="seconds per health check")
    args = ap.parse_args()

    paths = [Path(p) for p in args.configs] or sorted((ROOT / "configs" / "model").glob("*.yaml"))
    servers: dict[tuple, list[tuple[Path, dict]]] = defaultdict(list)
    for p in paths:
        cfg = yaml.safe_load(p.read_text())
        key = (cfg.get("host", "localhost"), int(cfg["port"]), cfg.get("served_model_name") or cfg["hf_model"])
        servers[key].append((p, cfg))

    dead = []
    for (host, port, served), entries in sorted(servers.items(), key=lambda kv: kv[0][1]):
        ids = served_models(host, port, args.timeout)
        names = ", ".join(cfg["model_path"] for _, cfg in entries)
        if ids is not None and served in ids:
            print(f"[ALIVE] {served} @ {host}:{port}  ({names})")
            continue
        if ids is None:
            why = "no response"
        else:
            why = f"port is serving {ids} instead -- pick another port or stop that server"
        print(f"[DEAD]  {served} @ {host}:{port}  ({names}): {why}")
        dead.append(entries[0][1])

    if dead:
        print("\nLaunch commands (in the `tts` env; prefix with CUDA_VISIBLE_DEVICES=... to pick GPUs;"
              " tensor-parallel-size must match the number of GPUs):\n")
        for cfg in dead:
            print(f"# {cfg.get('served_model_name') or cfg['hf_model']}")
            print(serve_command(cfg) + "\n")
    sys.exit(1 if dead else 0)


if __name__ == "__main__":
    main()
