from collections.abc import Iterator

import pytest

from app.core.config import get_settings


@pytest.fixture(autouse=True)
def _settings_not_replaced() -> Iterator[None]:
    before = get_settings()
    yield
    assert get_settings() is before, (
        "a test replaced the cached Settings; "
        "use monkeypatch.setattr(get_settings(), ...) instead of cache_clear()"
    )
