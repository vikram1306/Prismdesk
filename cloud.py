"""Start the hosted demo with a separate photo library per browser session."""
from pathlib import Path
from runpy import run_path

run_path(str(Path(__file__).with_name("app.py")), init_globals={"HOSTED_DEMO": True})
