"""Photos (JPG/PNG) uploaded as case documents: recognised, turned into a
one-page PDF the right way up, and read by the same OCR path as a scan."""

import shutil
from io import BytesIO

import pytest
from PIL import Image, ImageDraw, ImageFont
from pypdf import PdfReader

from app.services.pdf_extraction import (
    STATUS_FAILED,
    STATUS_OCR_EXTRACTED,
    extract_document,
    image_to_pdf,
    is_image,
)


def _photo(fmt: str, size=(600, 800), exif_orientation: int | None = None) -> bytes:
    img = Image.new("RGB", size, "white")
    out = BytesIO()
    if exif_orientation:
        exif = Image.Exif()
        exif[0x0112] = exif_orientation
        img.save(out, format=fmt, exif=exif)
    else:
        img.save(out, format=fmt)
    return out.getvalue()


def test_recognises_jpeg_and_png_but_not_pdf():
    assert is_image(_photo("JPEG"))
    assert is_image(_photo("PNG"))
    assert not is_image(b"%PDF-1.7\n...")
    assert not is_image(b"hello")


def test_photo_becomes_one_a4_sized_page():
    pdf = PdfReader(BytesIO(image_to_pdf(_photo("JPEG", size=(1240, 1754)))))
    assert len(pdf.pages) == 1
    box = pdf.pages[0].mediabox
    # Long side placed at A4 height (842 pt), whatever the photo's pixels.
    assert abs(float(box.height) - 842) < 2


def test_phone_rotation_is_applied():
    # EXIF 6 = "rotate 90°": a portrait photo stored sideways.
    pdf = PdfReader(BytesIO(image_to_pdf(_photo("JPEG", size=(800, 600), exif_orientation=6))))
    box = pdf.pages[0].mediabox
    assert float(box.height) > float(box.width)


def test_broken_image_is_failed_not_a_crash():
    broken = b"\xff\xd8\xff" + b"not really a jpeg"
    assert extract_document(broken).status == STATUS_FAILED


@pytest.mark.skipif(shutil.which("tesseract") is None, reason="Tesseract not installed")
def test_photo_of_typed_page_is_read_by_ocr():
    img = Image.new("RGB", (1240, 1754), "white")
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("DejaVuSans.ttf", 34)
    except OSError:
        font = ImageFont.load_default(size=34)
    lines = [
        "IN THE COURT OF THE SESSIONS JUDGE PUNE",
        "Bail Application No. 1367 of 2026",
        "The applicant was arrested on 14 March 2026",
        "under Section 379 of the Indian Penal Code.",
        "The application is allowed and the applicant",
        "is released on bail on furnishing a surety.",
    ]
    for i, line in enumerate(lines):
        draw.text((90, 160 + i * 70), line, fill="black", font=font)
    out = BytesIO()
    img.save(out, format="PNG")
    result = extract_document(out.getvalue())
    assert result.status == STATUS_OCR_EXTRACTED
    assert "1367" in result.text and "379" in result.text


def test_ocr_runs_at_low_priority_so_requests_are_not_starved():
    """Tesseract inherits the OCR thread's priority: on a tenth of a CPU a
    scan must not hold up every other request."""
    import subprocess
    import sys

    import pytest

    if not sys.platform.startswith("linux"):
        pytest.skip("thread priority is Linux-only")
    from app.routers.v2 import documents

    niceness = documents._OCR_POOL.submit(
        lambda: subprocess.run(["nice"], capture_output=True, text=True).stdout.strip()
    ).result(timeout=30)
    assert niceness == "19"
