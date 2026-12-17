"""Step-1 (preset) sweeps: tools/sweep.py with the defaults these sweeps always used.

    python tools/sweep_step1.py                     # qwen3.8-27b-xhigh, easy/medium/hard 0-19, seeds 0-4, ports 8002 8003
    python tools/sweep_step1.py --difficulties easy --indices 0-4 --seeds 0-1 --ports 8002 --per-port 4 --dry-run

Defaults: --task lcbpro --run steps1 --ports 8002 8003 --per-port 10 --retries 1, name step1-<model>-<timestamp>.
Every tools/sweep.py option works here too; see `python tools/sweep.py --help`.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from sweep import main, parse_load  # noqa: E402,F401  (parse_load: re-exported for old imports)

if __name__ == "__main__":
    main(defaults=dict(task="lcbpro", run="steps1", ports=[8002, 8003], per_port=10, retries=1),
         name_prefix="step1")
