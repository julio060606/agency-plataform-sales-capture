from pathlib import Path
import sys
import pytest
from fastapi.testclient import TestClient

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))


@pytest.fixture()
def temp_db_path(tmp_path: Path) -> Path:
    return tmp_path / "test_agency.db"


@pytest.fixture()
def test_settings(temp_db_path: Path):
    from app.config import Settings

    return Settings(
        LLM_PROVIDER="gemini",
        LLM_API_KEY="",
        LLM_MODEL="gemini-2.5-flash",
        DATABASE_URL=f"sqlite:///{temp_db_path.as_posix()}",
        WEBHOOK_ALERT_URL="",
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
