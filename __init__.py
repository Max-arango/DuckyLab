"""DuckyLab backend."""
import os
import sys

# El motor vive en <repo>/engine/duckylab_engine; permitir la importación
# sin instalación (pip install -e engine también es válido).
_ENGINE = os.path.join(os.path.dirname(__file__), "..", "..", "engine")
if os.path.isdir(_ENGINE) and _ENGINE not in sys.path:
    sys.path.insert(0, os.path.abspath(_ENGINE))
