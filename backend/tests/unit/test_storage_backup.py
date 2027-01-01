import io
from typing import Any

from botocore.exceptions import ClientError

from app.modules.storage import backup


class FakeS3:
    def __init__(self, objects: dict[str, tuple[bytes, str]] | None = None) -> None:
        self.objects = dict(objects or {})

    def get_object(self, Bucket: str, Key: str) -> dict[str, Any]:  # noqa: N803
        if Key not in self.objects:
            raise ClientError({"Error": {"Code": "NoSuchKey"}}, "GetObject")
        data, content_type = self.objects[Key]
        return {"Body": io.BytesIO(data), "ContentLength": len(data), "ContentType": content_type}

    def put_object(self, Bucket: str, Key: str, Body: Any, ContentType: str) -> None:  # noqa: N803
        self.objects[Key] = (Body.read(), ContentType)


def test_pack_then_load_keeps_bytes_and_content_type() -> None:
    source = FakeS3(
        {
            "ws/a/2027/01/f/data.csv": (b"a,b\n1,2\n", "text/csv"),
            "ws/a/2027/01/g/photo.png": (bytes(range(256)) * 300, "image/png"),
            "ws/a/2027/01/h/skipped.bin": (b"x", "application/octet-stream"),
        }
    )
    wanted = [f"etag {key}\n" for key in list(source.objects)[:2]]
    archive = io.BytesIO()

    backup.pack(source, "bucket", wanted, archive)
    target = FakeS3()
    count = backup.load(target, "bucket", io.BytesIO(archive.getvalue()))

    assert count == 2
    assert target.objects == {key: source.objects[key] for key in list(source.objects)[:2]}


def test_pack_goes_on_when_a_file_was_removed_after_listing() -> None:
    source = FakeS3({"ws/a/kept.csv": (b"1", "text/csv")})
    archive = io.BytesIO()

    backup.pack(source, "bucket", ["etag ws/a/gone.csv\n", "etag ws/a/kept.csv\n"], archive)
    target = FakeS3()

    assert backup.load(target, "bucket", io.BytesIO(archive.getvalue())) == 1
    assert list(target.objects) == ["ws/a/kept.csv"]
