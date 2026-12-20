"""Run the source package entry point from a checkout or release."""
from pathlib import Path
import runpy
import sys

if __name__ == "__main__":
    source = Path(__file__).resolve().parent / "app"
    sys.path.insert(0, str(source))
    runpy.run_path(str(source / "brain.py"), run_name="__main__")
