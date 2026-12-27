#!/usr/bin/python3
"""Run the real CLI, hiding the kernel release of the computer that takes the screenshots."""

import platform
import sys

sys.path.insert(0, "/src")

from linux_diagnostics.cli import main

platform.release = lambda: "6.12.9-demo"
sys.exit(main())
