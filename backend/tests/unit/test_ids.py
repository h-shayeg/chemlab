import uuid

from app.core.ids import new_id


def test_new_id_is_uuid7() -> None:
    generated = new_id()
    assert isinstance(generated, uuid.UUID)
    assert generated.version == 7


def test_new_id_uniqueness() -> None:
    ids = {new_id() for _ in range(1000)}
    assert len(ids) == 1000
