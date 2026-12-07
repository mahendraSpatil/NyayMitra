"""Image clean-up before OCR, for phone photos and photocopies.

Tesseract reads clean, evenly lit, straight, dark-on-white text best.
Phone photos have uneven light (one side darker), photocopies have
speckle and a slight tilt. Each step below fixes one of those, using only
Pillow and NumPy so there is no extra native install:

1. grey scale
2. even out the lighting: divide by an estimate of the bare paper
3. remove speckle: a 5x5 median filter
4. straighten: find the tilt (up to +-6 degrees) whose rows of ink line
   up best, and rotate back
(Otsu black-and-white conversion is available but off: it scored worse.)

Measured with evals/ocr_eval.py; see app/config.py OCR_PREPROCESS for how
it is used (only as a second attempt on pages that read badly or are
unevenly lit).
"""

import numpy as np
from PIL import Image, ImageFilter, ImageOps


def _paper_background(gray: Image.Image) -> np.ndarray:
    """The paper without the text: ink removed with a max filter on a
    quarter-size copy (fast), then smoothed and scaled back up."""
    w, h = gray.size
    small = gray.resize((max(1, w // 4), max(1, h // 4)), Image.BILINEAR)
    paper = small.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(8))
    return np.asarray(paper.resize((w, h), Image.BILINEAR), dtype=np.float32)


def even_lighting(gray: Image.Image) -> Image.Image:
    a = np.asarray(gray, dtype=np.float32)
    paper = np.maximum(_paper_background(gray), 1.0)
    out = np.clip(a / paper * 255.0, 0, 255).astype(np.uint8)
    return ImageOps.autocontrast(Image.fromarray(out), cutoff=1)


def uneven_lighting(image: Image.Image) -> float:
    """How unevenly the paper is lit: the spread (95th minus 5th
    percentile, 0-255) of the paper's brightness across the page, margins
    left out. Scans and photocopies measure 0-2; a phone photo with one
    darker side measured 56. Tesseract reads such a photo with high
    confidence but drops the dark part, so confidence alone misses it."""
    gray = ImageOps.grayscale(image)
    w, h = gray.size
    if w > 600:
        gray = gray.resize((600, max(1, int(h * 600 / w))), Image.BILINEAR)
    paper = _paper_background(gray)
    ph, pw = paper.shape
    core = paper[ph // 20: ph - ph // 20, pw // 20: pw - pw // 20]
    if core.size == 0:
        return 0.0
    return float(np.percentile(core, 95) - np.percentile(core, 5))


def _ink(gray: Image.Image, width: int = 900) -> np.ndarray:
    """A small black-and-white copy (True = ink) for measuring tilt."""
    w, h = gray.size
    scale = width / w if w > width else 1.0
    small = np.asarray(gray.resize((int(w * scale), int(h * scale)), Image.BILINEAR), dtype=np.float32)
    return small < (small.mean() - 1.5 * small.std() if small.std() > 0 else 128)


def _row_score(ink: np.ndarray, angle: float) -> float:
    img = Image.fromarray((ink * 255).astype(np.uint8)).rotate(angle, resample=Image.BILINEAR, fillcolor=0)
    rows = np.asarray(img, dtype=np.float32).sum(axis=1)
    return float(np.var(rows))  # text lines line up -> peaky rows -> high variance


def tilt_angle(gray: Image.Image, max_angle: float = 6.0) -> float:
    ink = _ink(gray)
    if ink.sum() < 50:
        return 0.0
    coarse = max(np.arange(-max_angle, max_angle + 0.01, 0.5), key=lambda a: _row_score(ink, a))
    return float(max(np.arange(coarse - 0.4, coarse + 0.41, 0.1), key=lambda a: _row_score(ink, a)))


def otsu_threshold(gray: Image.Image) -> int:
    """The grey level that best splits ink from paper (Otsu's method)."""
    hist = np.asarray(gray.histogram()[:256], dtype=np.float64)
    total = hist.sum()
    if total == 0:
        return 128
    levels = np.arange(256)
    w0 = np.cumsum(hist)
    w1 = total - w0
    m0 = np.cumsum(hist * levels)
    mean_all = m0[-1]
    with np.errstate(divide="ignore", invalid="ignore"):
        between = (mean_all * w0 / total - m0) ** 2 / (w0 * w1 / total)
    between[~np.isfinite(between)] = 0
    return int(np.argmax(between))


def black_and_white(gray: Image.Image) -> Image.Image:
    t = otsu_threshold(gray)
    return gray.point(lambda v: 255 if v > t else 0)


# Speckle removal. Measured with evals/ocr_eval.py on the real test scans,
# the tuning set and a fresh set: a 5x5 median filter scored best (a light
# Gaussian blur close behind); a 3x3 median and black-and-white conversion
# made Tesseract drop whole lines of a noisy photocopy.
DENOISE = ("median", 5)
BINARIZE = False


def _denoise(gray: Image.Image) -> Image.Image:
    kind, amount = DENOISE
    if kind == "gauss":
        return gray.filter(ImageFilter.GaussianBlur(amount))
    if kind == "median":
        return gray.filter(ImageFilter.MedianFilter(int(amount)))
    return gray


def prepare(image: Image.Image, binarize: bool | None = None) -> Image.Image:
    gray = ImageOps.grayscale(image)
    gray = even_lighting(gray)
    gray = _denoise(gray)
    angle = tilt_angle(gray)
    if abs(angle) >= 0.3:
        gray = gray.rotate(angle, resample=Image.BICUBIC, expand=True, fillcolor=255)
    if BINARIZE if binarize is None else binarize:
        gray = black_and_white(gray)
    return gray
