# /// script
# requires-python = ">=3.11"
# dependencies = ["playwright==1.56.0"]
# ///
"""Run the deadline simulation with the same Playwright driver as browser tests."""

import os
import subprocess
from pathlib import Path
import playwright

driver = Path(playwright.__file__).parent / "driver"
subprocess.run(
    [str(driver / "node"), str(Path(__file__).with_name("deadline.cjs"))],
    env=dict(os.environ, PW_DRIVER=str(driver / "package")),
    check=True,
)
