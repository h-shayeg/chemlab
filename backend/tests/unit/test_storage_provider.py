from urllib.parse import parse_qs, urlsplit

import pytest

from app.core.config import get_settings
from app.core.errors import NotConfigured
from app.modules.storage.provider import S3StorageProvider, attachment_disposition, get_storage


def _provider() -> S3StorageProvider:
    return S3StorageProvider(
        endpoint_url="http://storage:8333",
        public_endpoint_url="https://lab.example.com",
        region="us-east-1",
        bucket="chemlab-files",
        access_key="key",
        secret_key="secret",
        addressing_style="path",
    )


async def test_upload_url_is_public_and_signs_type_and_size() -> None:
    provider = _provider()
    url = urlsplit(await provider.presign_put("ws/1/a.csv", "text/csv", 5, 900))
    await provider.close()

    assert (url.netloc, url.path) == ("lab.example.com", "/chemlab-files/ws/1/a.csv")
    query = parse_qs(url.query)
    assert query["X-Amz-SignedHeaders"] == ["content-length;content-type;host"]
    assert not [name for name in query if "checksum" in name.lower()]


def test_download_is_always_an_attachment() -> None:
    value = attachment_disposition('طیف "1".html')

    assert value.startswith('attachment; filename="')
    assert value.split("filename*=")[1].startswith("UTF-8''%D8%B7")


def test_without_keys_storage_is_not_configured(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "s3_access_key", "")
    get_storage.cache_clear()

    with pytest.raises(NotConfigured):
        get_storage()


async def test_preview_url_is_inline_with_a_fixed_type() -> None:
    provider = _provider()
    url = urlsplit(await provider.presign_view("ws/1/a.thumb.webp", "image/webp", 3600))
    await provider.close()

    query = parse_qs(url.query)
    assert url.netloc == "lab.example.com"
    assert query["response-content-disposition"] == ["inline"]
    assert query["response-content-type"] == ["image/webp"]
