import os
from pathlib import Path
import sys
import pytest
from fastapi.testclient import TestClient

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

# Force isolated local SQLite BEFORE importing any app module so pytest never touches Neon.
_ISOLATED_DEFAULT_DB = (ROOT_DIR / ".pytest_cache" / "pytest_isolated.db").as_posix()
os.environ["DATABASE_URL"] = f"sqlite:///{_ISOLATED_DEFAULT_DB}"
os.environ["WEBHOOK_ALERT_URL"] = ""
os.environ["LLM_API_KEY"] = ""


@pytest.fixture()
def temp_db_path(tmp_path: Path) -> Path:
    return tmp_path / "test_agency.db"


@pytest.fixture()
def test_settings(temp_db_path: Path, tmp_path: Path):
    from app.config import Settings

    return Settings(
        LLM_PROVIDER="gemini",
        LLM_API_KEY="",
        LLM_MODEL="gemini-2.5-flash",
        DATABASE_URL=f"sqlite:///{temp_db_path.as_posix()}",
        OUTPUT_DIR=(tmp_path / "output").as_posix(),
        WEBHOOK_ALERT_URL="",
        CORS_ORIGINS="http://localhost:5173,http://127.0.0.1:5173",
        APP_HOST="127.0.0.1",
        APP_PORT=8000,
        APP_ENV="test",
    )


@pytest.fixture()
def client(test_settings, temp_db_path: Path):
    from app.config import get_settings
    from app.db.database import init_db
    from app.main import create_app

    init_db(temp_db_path)
    app = create_app(settings_override=test_settings)
    app.dependency_overrides[get_settings] = lambda: test_settings

    with TestClient(app) as test_client:
        yield test_client
