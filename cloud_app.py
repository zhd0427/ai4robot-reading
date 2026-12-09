"""Hosted entry point; the actual application and navigation remain in app.py."""
import os
import runpy
from pathlib import Path

os.environ["AI4ROBOT_RUNTIME"] = "public"
runpy.run_path(str(Path(__file__).with_name("app.py")), run_name="__main__")
