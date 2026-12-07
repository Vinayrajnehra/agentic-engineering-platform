from pathlib import Path
import os
ROOT = Path(__file__).resolve().parents[1]
DATA = Path(os.getenv("DATA_DIR", ROOT / "data"))
ARTIFACTS = Path(os.getenv("ARTIFACT_DIR", ROOT / "generated"))
DB = Path(os.getenv("DB_PATH", DATA / "shortener.db"))
DATA.mkdir(parents=True, exist_ok=True)
ARTIFACTS.mkdir(parents=True, exist_ok=True)
