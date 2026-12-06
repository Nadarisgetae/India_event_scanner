import asyncio
import pytest
from app.config import settings
from app.db import init_db
from app.gateway.key_pool import key_pool


@pytest.fixture(scope="session", autouse=True)
def isolate_test_sqlite(tmp_path_factory):
    """Route all test database reads/writes to an isolated temp SQLite file and avoid consuming live user API keys."""
    orig_path = settings.SQLITE_PATH
    orig_keys = list(key_pool.keys)
    key_pool.keys = []
    key_pool._initialized = True
    test_db = tmp_path_factory.mktemp("scanner_db") / "test_scanner.db"
    settings.SQLITE_PATH = str(test_db)
    asyncio.run(init_db())
    yield
    settings.SQLITE_PATH = orig_path
    key_pool.keys = orig_keys
