from pathlib import Path

from config import settings

# EasyOCR loads model weights on first use. Keep one reader for the whole
# process and build it lazily so native-text PDFs never pay that cost.
_reader = None


def _get_reader():
    global _reader
    if _reader is None:
        import easyocr
        _reader = easyocr.Reader(["en"], gpu=False, verbose=False)
    return _reader


def _extract_native(path: Path) -> str:
    """Stage 1 -- pdfplumber reads the PDF's native text layer plus any tables
    it can detect from grid lines. Employer-issued Form 16s are digitally
    generated and almost always have a full text layer."""
    import pdfplumber

    parts = []
    with pdfplumber.open(str(path)) as pdf:
        for page in pdf.pages:
            if page.page_number > 1:
                parts.append("\f")
            text = page.extract_text() or ""
            if text:
                parts.append(text)
            for table in page.extract_tables() or []:
                for row in table:
                    cells = [c.strip() for c in row if c]
                    if cells:
                        parts.append(" | ".join(cells))
    return "\n".join(parts).strip()


def _extract_ocr(path: Path) -> str:
    """Stage 2 -- scanned PDF. pymupdf renders each page as a greyscale image
    at OCR_DPI and EasyOCR reads it."""
    import fitz
    import numpy as np

    reader = _get_reader()
    parts = []

    doc = fitz.open(str(path))
    try:
        for page in doc:
            if page.number:
                parts.append("\f")
            pix = page.get_pixmap(dpi=settings.OCR_DPI, colorspace=fitz.csGRAY)
            img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width)
            for line in reader.readtext(img, detail=0, paragraph=True):
                parts.append(line)
    finally:
        doc.close()

    return "\n".join(parts).strip()


def extract_text_from_pdf(path) -> tuple[str, str]:
    """Returns (text, method) where method is one of
    "native_pdf" | "easyocr_fallback" | "failed". Never raises."""
    path = Path(path)
    errors = []
    text = ""

    try:
        text = _extract_native(path)
        if len(text) >= settings.MIN_NATIVE_TEXT_LENGTH:
            return text, "native_pdf"
    except Exception as e:
        errors.append(f"pdfplumber failed on {path.name}: {e}")

    try:
        ocr_text = _extract_ocr(path)
        if ocr_text:
            return ocr_text, "easyocr_fallback"
    except Exception as e:
        errors.append(f"easyocr failed on {path.name}: {e}")

    # Native text existed but fell below the threshold and OCR added nothing --
    # returning the short native text still beats returning nothing.
    if text:
        return text, "native_pdf"

    return "", "failed"
