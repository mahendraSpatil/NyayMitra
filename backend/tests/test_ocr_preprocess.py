"""OCR clean-up (app/services/ocr/preprocess.py) and the checks around the
second read (app/services/ocr/tesseract.py). Pure image maths: no Tesseract."""

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from app.config import settings
from app.services.ocr.preprocess import even_lighting, prepare, tilt_angle, uneven_lighting
from app.services.ocr.tesseract import _distrust_unconfirmed_numbers, _reads_badly


def _page(tilt: float = 0.0) -> Image.Image:
    img = Image.new("L", (1200, 1600), 255)
    d = ImageDraw.Draw(img)
    font = ImageFont.load_default(size=36)
    for i in range(12):
        d.text((100, 150 + i * 90), "FIR No. 214/2026 Section 379 IPC Pune", font=font, fill=20)
    return img.rotate(tilt, resample=Image.BICUBIC, fillcolor=255) if tilt else img


def _phone_photo(img: Image.Image) -> Image.Image:
    a = np.asarray(img, dtype=np.float32)
    h, w = a.shape
    shade = np.linspace(0, 90, w)[None, :] + np.linspace(0, 60, h)[:, None]
    return Image.fromarray(np.clip(a * 0.8 - shade * 0.6 + 25, 0, 255).astype(np.uint8))


def test_scan_is_evenly_lit_and_phone_photo_is_not():
    assert uneven_lighting(_page()) < 5
    assert uneven_lighting(_phone_photo(_page())) > settings.ocr_uneven_light


def test_even_lighting_flattens_the_paper():
    photo = _phone_photo(_page())
    assert uneven_lighting(even_lighting(photo)) < uneven_lighting(photo) / 3


def test_tilt_is_found_and_removed():
    tilted = _page(tilt=3.0)
    assert abs(abs(tilt_angle(tilted)) - 3.0) < 0.5
    assert abs(tilt_angle(prepare(tilted))) < 0.5


def test_straight_page_is_not_rotated():
    assert abs(tilt_angle(_page())) < 0.3


def test_reads_badly():
    assert _reads_badly([(0, 1, 99.0)] * 5)  # too few words
    assert _reads_badly([(0, 1, 70.0)] * 40)  # low confidence
    assert not _reads_badly([(0, 1, 95.0)] * 40)


def test_number_only_the_second_read_saw_is_not_trusted():
    text = "FIR No. 214/2026 arrested on 14/03/2026"
    words = [(0, 3, 96.0), (8, 16, 96.0), (29, 39, 96.0)]
    out = _distrust_unconfirmed_numbers(text, words, first_text="FIR No. 214/2026 arrested on 1A/03/2O26")
    assert out[0][2] == 96.0  # no digits
    assert out[1][2] == 96.0  # both reads agree on 214/2026
    assert out[2][2] < settings.ocr_uncertain_word_confidence  # "14", "2026" differ from the first read
