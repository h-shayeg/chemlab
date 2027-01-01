"""What happens to a stored file afterwards: its checksum and a small preview."""

import asyncio
import hashlib
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from tempfile import SpooledTemporaryFile
from typing import IO
from uuid import UUID

from PIL import Image, ImageOps

from app.core.logging import get_logger
from app.core.uow import uow
from app.modules.storage import repository
from app.modules.storage.provider import ObjectMissing, StorageProvider

THUMBNAIL_SIDE = 320
THUMBNAIL_TYPE = "image/webp"
# Bigger images are kept as they are, just without a preview.
MAX_SOURCE_BYTES = 40 * 1024 * 1024
# The worker container has 512 MB in all.
MAX_SOURCE_PIXELS = 30_000_000
FORMATS = ("JPEG", "PNG", "WEBP", "GIF", "TIFF", "BMP")
SPOOL_BYTES = 4 * 1024 * 1024

# One at a time: a decoded image can take hundreds of MB.
_render_pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="thumbnail")


def thumbnail_key(storage_key: str) -> str:
    return f"{storage_key}.thumb.webp"


def _to_8_bit(image: Image.Image) -> Image.Image:
    """Microscope images are often 16-bit; stretch their range instead of clipping it."""
    wide = image.convert("I")
    low, high = wide.getextrema()
    assert isinstance(low, int | float) and isinstance(high, int | float)  # noqa: S101
    scale = 255 / max(high - low, 1)
    return wide.point(lambda value: value * scale - low * scale).convert("L")


def make_thumbnail(source: IO[bytes]) -> bytes | None:
    """A WEBP preview, or None when the bytes are not an image we can show."""
    try:
        with Image.open(source, formats=FORMATS) as image:
            if image.width * image.height > MAX_SOURCE_PIXELS:
                return None
            # JPEG only: decode at a smaller scale to save memory.
            image.draft("RGB", (THUMBNAIL_SIDE, THUMBNAIL_SIDE))
            # In place, so that an upright image is not copied.
            ImageOps.exif_transpose(image, in_place=True)
            picture: Image.Image = image
            if picture.mode == "I" or picture.mode.startswith("I;16"):
                picture = _to_8_bit(picture)
            elif picture.mode not in ("RGB", "RGBA", "L"):
                alpha = picture.has_transparency_data
                picture = picture.convert("RGBA" if alpha else "RGB")
            picture.thumbnail((THUMBNAIL_SIDE, THUMBNAIL_SIDE))
            out = BytesIO()
            picture.save(out, "WEBP", quality=80)
            return out.getvalue()
    except Exception as error:
        # A broken or unusual file is the user's data, not a fault to retry.
        get_logger().info("thumbnail_skipped", error=type(error).__name__)
        return None


async def process_file(storage: StorageProvider, file_id: UUID) -> None:
    """Safe to run again: a file that already has its checksum is left alone."""
    async with uow() as unit:
        file = await repository.get_any(unit.session, file_id)
        if file is None or file.status != "ready" or file.sha256 is not None:
            return
        key, size = file.storage_key, file.size_bytes
        wants_preview = file.mime_type.startswith("image/") and size <= MAX_SOURCE_BYTES

    # No transaction is held while a large file is read.
    digest = hashlib.sha256()
    preview: bytes | None = None
    with SpooledTemporaryFile(max_size=SPOOL_BYTES) as copy:
        try:
            async for chunk in storage.iter_chunks(key):
                digest.update(chunk)
                if wants_preview:
                    copy.write(chunk)
        except ObjectMissing:
            get_logger().warning("processing_object_missing", file_id=str(file_id))
            return
        if wants_preview:
            copy.seek(0)
            loop = asyncio.get_running_loop()
            preview = await loop.run_in_executor(_render_pool, make_thumbnail, copy)

    if preview is not None:
        await storage.put_bytes(thumbnail_key(key), preview, THUMBNAIL_TYPE)

    async with uow() as unit:
        file = await repository.get_any(unit.session, file_id, for_update=True)
        if file is None:
            return
        if file.purged_at is not None:
            # Cleaned up while we were reading it: leave nothing behind.
            await storage.delete(thumbnail_key(key))
            return
        file.sha256 = digest.hexdigest()
        file.thumbnail_key = thumbnail_key(key) if preview is not None else None
