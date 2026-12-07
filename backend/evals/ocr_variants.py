"""Named OCR settings to compare in evals/ocr_eval.py (applied in each worker).

Tried while tuning and dropped (scores in the commit message): black-and-white
conversion, 3x3 median, Gaussian blur 1 and 2, retry thresholds 85 and 92.
"""

from app.config import settings

VARIANTS = {}


def variant(fn):
    VARIANTS[fn.__name__] = fn
    return fn


@variant
def baseline():
    """Settings as configured (OCR_PREPROCESS=auto by default)."""


@variant
def off():
    """No clean-up: how the app read scans before."""
    settings.ocr_preprocess = "off"


@variant
def always():
    """Always read the cleaned-up copy."""
    settings.ocr_preprocess = "always"


def apply(name: str) -> None:
    VARIANTS[name]()
