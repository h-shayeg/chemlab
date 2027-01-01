from uuid import uuid4

from app.bot import quick_capture as qc


def test_button_data_round_trips_within_telegram_limit() -> None:
    for choice in (qc.Choice("r", uuid4(), uuid4()), qc.Choice("k", uuid4())):
        data = qc.pack(choice)
        assert len(data.encode()) <= 64
        assert qc.unpack(data) == choice


def test_bad_button_data_is_ignored() -> None:
    for data in ("", "x:k:abc", "qc:z:abc", "qc:k:!!!", "qc:a:AAAAAAAAAAAAAAAAAAAAAA"):
        assert qc.unpack(data) is None
