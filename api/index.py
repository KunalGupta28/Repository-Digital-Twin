import os
import sys

# Ensure project root is on sys.path for src.* imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.api.main import app  # noqa: E402, F401
