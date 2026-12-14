"""Validate a bounded batch before publishing its session directory."""
import asyncio
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi import HTTPException, UploadFile
import pymupdf

MAX_BYTES = 10 * 1024 * 1024
MAX_BATCH_BYTES = 32 * 1024 * 1024


def _check_pdf(data: bytes) -> None:
    if not data.startswith(b"%PDF-"):
        raise HTTPException(400, "Upload a PDF document.")
    try:
        with pymupdf.open(stream=data, filetype="pdf") as doc:
            if doc.needs_pass or not 1 <= len(doc) <= 80:
                raise HTTPException(400, "Provide an unlocked PDF of 1 to 80 pages.")
    except (RuntimeError, ValueError) as exc:
        raise HTTPException(400, "The PDF could not be read.") from exc


async def save_uploads(files: list[UploadFile], directory: Path) -> list[str]:
    directory.parent.mkdir(parents=True, exist_ok=True)
    seen = set()
    total = 0
    names = []
    with TemporaryDirectory(dir=directory.parent) as temporary:
        batch = Path(temporary) / "batch"
        batch.mkdir()
        for index, upload in enumerate(files):
            data = await upload.read(MAX_BYTES + 1)
            total += len(data)
            if len(data) > MAX_BYTES or total > MAX_BATCH_BYTES:
                raise HTTPException(413, "Each PDF must fit within 10 MiB and the batch within 32 MiB.")
            if Path(upload.filename or "").suffix.lower() != ".pdf":
                raise HTTPException(400, "Choose PDF files.")
            digest = sha256(data).digest()
            from config import settings
            if settings.APP_MODE == "demo":
                from demo.fixtures import sample_digests
                if digest not in sample_digests():
                    raise HTTPException(400, "Demo mode accepts only the bundled synthetic PDFs.")
            if digest in seen:
                raise HTTPException(400, "The same document was uploaded twice.")
            seen.add(digest)
            await asyncio.to_thread(_check_pdf, data)
            name = f"document-{index + 1}.pdf"
            await asyncio.to_thread((batch / name).write_bytes, data)
            names.append(name)
        batch.rename(directory)
    return [str(directory / name) for name in names]
