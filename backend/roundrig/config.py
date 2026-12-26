import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = os.environ.get("ROUNDRIG_BASE_PATH", "/roundrig")
DIST = Path(os.environ.get("ROUNDRIG_FRONTEND_DIST", ROOT / "frontend" / "dist"))
RESULTS = Path(os.environ.get("ROUNDRIG_RESULTS_DIR", ROOT / "backend" / "results"))
VAR = Path(os.environ.get("ROUNDRIG_VAR_DIR", ROOT / "backend" / "var"))
SECURE = os.environ.get("ROUNDRIG_SECURE_COOKIES", "").lower() == "true"
