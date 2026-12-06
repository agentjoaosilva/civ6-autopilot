"""Civ6 autopilot and batch runner for the civ-mcp bridge. Usage: t CMD [CMD ...] (see autopilot/cli.py)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # python -I leaves the script's folder out
from autopilot.cli import main  # noqa: E402

main(sys.argv[1:])
