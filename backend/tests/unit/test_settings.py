import pytest
from pydantic import ValidationError

from app.config.settings import Settings


@pytest.mark.parametrize("name", ["Mars/Base", "../etc/passwd"])
def test_an_unknown_time_zone_stops_the_app(name, monkeypatch):
    monkeypatch.setenv("APP_TIMEZONE", name)
    with pytest.raises(ValidationError, match="APP_TIMEZONE"):
        Settings()
