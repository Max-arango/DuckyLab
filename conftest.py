import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENGINE_DIR = os.path.join(REPO, "engine")
BACKEND_DIR = os.path.join(REPO, "backend")
for p in (ENGINE_DIR, BACKEND_DIR):
    if p not in sys.path:
        sys.path.insert(0, p)
