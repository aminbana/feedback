"""Run one experiment.

    python main.py --model qwen3.8-27b-medium --task lcbpro_detailed --run steps5_history
    python main.py --model qwen3.8-27b-medium --task lcbpro_aggregate --run steps5_fresh \\
        task.difficulty=medium task.index=17 run.seed=2 model.port=8003

--model/--task/--run take a config name (configs/<kind>/<name>.yaml) or a path. Trailing
`namespace.key=value` arguments override YAML values (namespaces: model, task, run, evaluator).
Exit code: 0 finished or already done, 1 failed (no done.txt), 2 locked by another process.
"""
from __future__ import annotations

import argparse
import json
import sys

from fbloop.config import resolve


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", required=True)
    ap.add_argument("--task", required=True)
    ap.add_argument("--run", required=True)
    ap.add_argument("overrides", nargs="*", help="namespace.key=value")
    ap.add_argument("--print-config", action="store_true", help="print the resolved configs and exit")
    ap.add_argument("--print-prompt", action="store_true", help="print the round-1 prompt and exit")
    args = ap.parse_args(argv)

    cfgs = resolve(args.model, args.task, args.run, args.overrides)
    if args.print_config:
        print(json.dumps(cfgs.to_json(), indent=1))
        return 0
    if args.print_prompt:
        import tempfile
        from pathlib import Path

        from fbloop.prompts import load_prompts
        from fbloop.tasks import get_task_class
        task_cls = get_task_class(cfgs.task["task"])
        with tempfile.TemporaryDirectory() as tmp:
            task = task_cls(cfgs.task, load_prompts(cfgs.task["prompt_template"], task_cls.name), Path(tmp))
            print(task.initial_prompt())
        return 0

    from fbloop.loop import Runner
    return Runner(cfgs).run()


if __name__ == "__main__":
    sys.exit(main())
