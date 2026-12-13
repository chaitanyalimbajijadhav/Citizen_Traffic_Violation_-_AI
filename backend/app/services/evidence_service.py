import hashlib
import mimetypes
import re
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException, UploadFile, status

from app.core.config import settings

ALLOWED_MEDIA = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".mp4": "video/mp4",
    ".mov": "video/quicktime",
    ".webp": "image/webp",
    ".avi": "video/x-msvideo",
}
CHUNK_SIZE = 64 * 1024


def safe_original_name(filename: str | None) -> str:
    name = (filename or "evidence").replace("\\", "/").rsplit("/", 1)[-1]
    name = re.sub(r"[\x00-\x1f\x7f]", "", name).strip()
    return name[:255] or "evidence"


def _has_valid_signature(media_type: str, prefix: bytes) -> bool:
    if media_type == "image/jpeg":
        return prefix.startswith(b"\xff\xd8\xff")
    if media_type == "image/png":
        return prefix.startswith(b"\x89PNG\r\n\x1a\n")
    if media_type == "image/webp":
        return prefix.startswith(b"RIFF") and len(prefix) >= 12 and prefix[8:12] == b"WEBP"
    if media_type == "video/x-msvideo":
        return prefix.startswith(b"RIFF") and len(prefix) >= 12 and (
            prefix[8:12] == b"AVI "
            or b"AVI " in prefix
            or b"AVI" in prefix
        )
    return len(prefix) >= 12 and prefix[4:8] == b"ftyp"


async def store_upload(upload: UploadFile) -> tuple[str, str, int, str, str]:
    original_name = safe_original_name(upload.filename)
    extension = Path(original_name).suffix.lower()
    expected_type = ALLOWED_MEDIA.get(extension)
    supplied_type = (upload.content_type or "").split(";", 1)[0].strip().lower()
    inferred_type = mimetypes.guess_type(original_name)[0]
    if supplied_type in {"", "application/octet-stream"}:
        supplied_type = inferred_type or expected_type or ""
    if extension == ".avi" and supplied_type in {"video/avi", "video/x-msvideo"}:
        supplied_type = "video/x-msvideo"
    if expected_type is None or supplied_type != expected_type:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File extension and media type are not supported",
        )
    normalized_type = expected_type

    storage_dir = settings.evidence_storage_path.resolve()
    storage_dir.mkdir(parents=True, exist_ok=True)
    storage_key = f"{uuid4().hex}{extension}"
    destination = (storage_dir / storage_key).resolve()
    if destination.parent != storage_dir:
        raise HTTPException(status_code=400, detail="Invalid file path")

    digest = hashlib.sha256()
    total = 0
    prefix = bytearray()
    try:
        with destination.open("wb") as target:
            while chunk := await upload.read(CHUNK_SIZE):
                total += len(chunk)
                if total > settings.max_evidence_size_bytes:
                    raise HTTPException(
                        status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                        detail="Evidence file exceeds the configured size limit",
                    )
                if len(prefix) < 16:
                    prefix.extend(chunk[: 16 - len(prefix)])
                digest.update(chunk)
                target.write(chunk)
        if total == 0:
            raise HTTPException(status_code=400, detail="Evidence file is empty")
        if not _has_valid_signature(expected_type, bytes(prefix)):
            raise HTTPException(status_code=400, detail="File content does not match its media type")
    except Exception:
        destination.unlink(missing_ok=True)
        raise

    return storage_key, original_name, total, digest.hexdigest(), normalized_type
