"""Entry point: python main.py --model <model> --task <task> --run <run> [namespace.key=value ...]"""
import sys

from fbloop.cli import main

if __name__ == "__main__":
    sys.exit(main())
