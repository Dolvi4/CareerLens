"""Core processing modules for CareerLens."""

import sys
from pathlib import Path

# Ensure project root is on sys.path whenever any modules.* submodule is imported
_PROJECT_ROOT = str(Path(__file__).resolve().parent.parent)
if _PROJECT_ROOT in sys.path:
    sys.path.remove(_PROJECT_ROOT)
sys.path.insert(0, _PROJECT_ROOT)
