import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _as_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


class AppConfig:
    host: str = os.getenv("AGYDECK_HOST", "127.0.0.1")
    port: int = int(os.getenv("AGYDECK_PORT", "8420"))
    agy_bin: str = os.getenv("AGY_BIN", "agy")
    workspace: Path = Path(os.getenv("AGY_WORKSPACE", str(BASE_DIR / "workspace"))).resolve()
    timeout_seconds: int = int(os.getenv("AGY_TIMEOUT_SECONDS", "300"))
    sandbox: bool = _as_bool(os.getenv("AGY_SANDBOX"), default=True)
    access_token: str = os.getenv("AGYDECK_ACCESS_TOKEN", "").strip()
    db_path: Path = Path(os.getenv("AGYDECK_DB_PATH", str(BASE_DIR / "data" / "agydeck.db"))).resolve()
    demo_mode: bool = _as_bool(os.getenv("AGYDECK_DEMO_MODE"), default=False)
    frontend_dir: Path = BASE_DIR / "frontend"


config = AppConfig()
config.workspace.mkdir(parents=True, exist_ok=True)
config.db_path.parent.mkdir(parents=True, exist_ok=True)
