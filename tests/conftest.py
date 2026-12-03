from pathlib import Path

import pytest

from humanizer_mcp.config import Settings
from humanizer_mcp.services import EditorialService


@pytest.fixture(scope="session")
def service():
    return EditorialService()


@pytest.fixture
def settings():
    return Settings.model_construct()


@pytest.fixture(scope="session")
def project_root():
    return Path(__file__).resolve().parents[1]
