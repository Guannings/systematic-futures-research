import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
for folder in ("gold-donchian", "index-trend/index-futures"):
    sys.path.insert(0, str(REPO / folder))
