"""Generates a set of realistic scanned-FIR PDFs with known correct facts,
for measuring OCR + fact extraction (evals/ocr_eval.py).

Each document = one text template (English, Hindi or Marathi; different
layouts, date formats and Acts) rendered as a page image, then degraded
the way real phone photos and photocopies are (blur, noise, skew, low
resolution, JPEG, faded ink, uneven light). Seeded, so every run makes
the same set.

    python -m evals.ocr_synth <output folder> [seed]

Writes <name>.pdf files and truth.json:
  {"<name>.pdf": {"fir_number": "214/2026", "sections": ["379 IPC"],
                  "dates": {"arrest": "2026-03-14", "hearing": "2026-07-22"},
                  "template": "...", "degradation": "..."}}
Needs a Devanagari font with complex-script shaping (Pillow built with
libraqm), e.g. Noto Sans Devanagari on Linux.
"""

import json
import random
import sys
from datetime import date
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONTS = {
    "serif": "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
    "sans": "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "mono": "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
    "deva": "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",
}
MONTHS = ["January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]
DEVA_DIGITS = str.maketrans("0123456789", "०१२३४५६७८९")
STATION_DEVA = {"Swargate": "स्वारगेट", "Kothrud": "कोथरूड", "Hadapsar": "हडपसर",
                "Shivajinagar": "शिवाजीनगर", "Yerawada": "येरवडा", "Deccan": "डेक्कन"}
DPI = 200  # page images are drawn at this resolution
PAGE_W, PAGE_H = int(8.27 * DPI), int(11.69 * DPI)  # A4


def long_date(d: date) -> str:
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}"


def dmy(d: date, sep: str = "/") -> str:
    return f"{d.day:02d}{sep}{d.month:02d}{sep}{d.year}"


def facts(rng: random.Random) -> dict:
    year = 2026
    arrest = date(year, rng.randint(1, 9), rng.randint(1, 28))
    hearing = date(year, min(12, arrest.month + rng.randint(1, 3)), rng.randint(1, 28))
    return {
        "fir": f"{rng.randint(12, 980)}/{year}",
        "station": rng.choice(["Swargate", "Kothrud", "Hadapsar", "Shivajinagar", "Yerawada", "Deccan"]),
        "name": rng.choice(["Ramesh Kale", "Suresh Pawar", "Anil More", "Vijay Shinde", "Prakash Jadhav"]),
        "ipc": rng.choice(["379", "420", "323", "457", "380"]),
        "ipc2": rng.choice(["411", "34", "506"]),
        "bns": rng.choice(["303(2)", "318(4)", "115(2)", "331(4)"]),
        "arrest": arrest,
        "hearing": hearing,
    }


def t_narrative(f):  # like the real 4_scan_clean_fir.pdf
    lines = [
        f"FIRST INFORMATION REPORT (FIR) No. {f['fir']}",
        f"Police Station: {f['station']}, Pune City",
        f"Under Section {f['ipc']} of the Indian Penal Code",
        "",
        f"The accused, {f['name']}, was arrested on {long_date(f['arrest'])}.",
        "He has been in custody since that date.",
        f"The next hearing is on {long_date(f['hearing'])} before the Sessions Court.",
    ]
    truth = {"fir_number": f["fir"], "sections": [f"{f['ipc']} IPC"],
             "dates": {"arrest": f["arrest"].isoformat(), "hearing": f["hearing"].isoformat()}}
    return lines, truth, "en"


def t_form(f):  # police form with labelled fields
    lines = [
        "FIRST INFORMATION REPORT",
        "(Under Section 173 B.N.S.S.)",
        f"1. District: Pune City    P.S.: {f['station']}    FIR No.: {f['fir']}",
        f"2. Acts / Sections: Indian Penal Code, 1860  {f['ipc']}, {f['ipc2']}",
        f"3. Date of arrest: {dmy(f['arrest'])}",
        f"4. Next date of hearing: {dmy(f['hearing'])}",
        f"5. Name of accused: {f['name']}",
    ]
    truth = {"fir_number": f["fir"], "sections": [f"{f['ipc']} IPC", f"{f['ipc2']} IPC"],
             "dates": {"arrest": f["arrest"].isoformat(), "hearing": f["hearing"].isoformat()}}
    return lines, truth, "en"


def t_bns(f):  # new-law FIR, dashed dates
    lines = [
        f"F.I.R. No. {f['fir']}   Police Station {f['station']}",
        f"Offence under Section {f['bns']} of the Bharatiya Nyaya Sanhita, 2023.",
        "",
        f"The accused {f['name']} was taken into custody and arrested on {dmy(f['arrest'], '-')}.",
        f"The matter is listed for hearing on {dmy(f['hearing'], '-')} before the JMFC, Pune.",
    ]
    truth = {"fir_number": f["fir"], "sections": [f"{f['bns']} BNS"],
             "dates": {"arrest": f["arrest"].isoformat(), "hearing": f["hearing"].isoformat()}}
    return lines, truth, "en"


def t_marathi(f, deva_digits=True):
    tr = (lambda s: s.translate(DEVA_DIGITS)) if deva_digits else (lambda s: s)
    lines = [
        "प्रथम खबर अहवाल",
        f"पोलीस ठाणे: {STATION_DEVA[f['station']]}, पुणे शहर",
        f"गु.र. क्रमांक {f['fir']}",
        f"भारतीय दंड संहिता कलम {tr(f['ipc'])} अन्वये गुन्हा दाखल करण्यात आला.",
        f"आरोपी यास दिनांक {tr(dmy(f['arrest']))} रोजी अटक करण्यात आली.",
        f"आरोपीची पुढील सुनावणी दिनांक {tr(dmy(f['hearing']))} रोजी सत्र न्यायालय, पुणे येथे होईल.",
    ]
    truth = {"fir_number": f["fir"], "sections": [f"{f['ipc']} IPC"],
             "dates": {"arrest": f["arrest"].isoformat(), "hearing": f["hearing"].isoformat()}}
    return lines, truth, "deva"


def t_hindi(f):
    lines = [
        "प्रथम सूचना रिपोर्ट",
        f"थाना: {STATION_DEVA[f['station']]}, पुणे    प्राथमिकी संख्या {f['fir']}",
        f"भारतीय दंड संहिता की धारा {f['ipc']} के अंतर्गत मामला दर्ज किया गया।",
        f"गिरफ्तारी की तारीख: {dmy(f['arrest'])}",
        f"अगली सुनवाई तारीख: {dmy(f['hearing'])}",
    ]
    truth = {"fir_number": f["fir"], "sections": [f"{f['ipc']} IPC"],
             "dates": {"arrest": f["arrest"].isoformat(), "hearing": f["hearing"].isoformat()}}
    return lines, truth, "deva"


TEMPLATES = {
    "narrative": t_narrative,
    "form": t_form,
    "bns": t_bns,
    "marathi": t_marathi,
    "marathi-latin-digits": lambda f: t_marathi(f, deva_digits=False),
    "hindi": t_hindi,
}


def render(lines: list[str], script: str, rng: random.Random) -> Image.Image:
    font_path = FONTS["deva"] if script == "deva" else FONTS[rng.choice(["serif", "sans", "mono"])]
    size = rng.choice([30, 34, 38])  # ~11-14 pt at 200 dpi
    font = ImageFont.truetype(font_path, size)
    img = Image.new("L", (PAGE_W, PAGE_H), 255)
    d = ImageDraw.Draw(img)
    y = int(0.12 * PAGE_H)
    x = int(0.09 * PAGE_W)
    for line in lines:
        if line:
            d.text((x, y), line, font=font, fill=rng.randint(0, 40))
        y += int(size * 1.9)
    return img


def degrade(img: Image.Image, kind: str, rng: random.Random) -> Image.Image:
    a = np.asarray(img).astype(np.float32)
    np_rng = np.random.default_rng(rng.randint(0, 2**31))

    def noise(sigma):
        return a + np_rng.normal(0, sigma, a.shape)

    def to_img(arr):
        return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))

    if kind == "clean":
        return img
    if kind == "blur":
        return img.filter(ImageFilter.GaussianBlur(1.6))
    if kind == "noise":
        return to_img(noise(38))
    if kind == "skew":
        return img.rotate(rng.choice([-1, 1]) * rng.uniform(2.0, 4.0), resample=Image.BICUBIC, fillcolor=255)
    if kind == "low-res":
        small = img.resize((PAGE_W // 3, PAGE_H // 3), Image.BILINEAR)
        return small.resize((PAGE_W, PAGE_H), Image.BILINEAR)
    if kind == "jpeg":
        from io import BytesIO
        buf = BytesIO()
        img.filter(ImageFilter.GaussianBlur(0.8)).save(buf, "JPEG", quality=12)
        return Image.open(BytesIO(buf.getvalue())).convert("L")
    if kind == "faded":
        return to_img(255 - (255 - a) * 0.35 + np_rng.normal(0, 6, a.shape))
    if kind == "photocopy":  # like 6_scan_bad_photocopy_fir.pdf
        rot = img.rotate(rng.choice([-1, 1]) * rng.uniform(1.5, 3.0), resample=Image.BICUBIC, fillcolor=255)
        a = np.asarray(rot.filter(ImageFilter.GaussianBlur(1.4))).astype(np.float32)
        speck = np_rng.random(a.shape) < 0.01
        a = noise(30)
        a[speck] = 40
        return to_img(a)
    if kind == "phone-photo":  # uneven light, slight blur, grey paper
        h, w = a.shape
        grad = np.linspace(0, 90, w)[None, :] + np.linspace(0, 60, h)[:, None]
        a2 = np.asarray(img.filter(ImageFilter.GaussianBlur(1.1))).astype(np.float32)
        return to_img(a2 * 0.8 - grad * 0.6 + 25 + np_rng.normal(0, 10, a.shape))
    raise ValueError(kind)


DEGRADATIONS = ["clean", "blur", "noise", "skew", "low-res", "jpeg", "faded", "photocopy", "phone-photo"]


def build(out: Path, per_combo: int = 1, seed: int = 2026) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    truth = {}
    for tname, template in TEMPLATES.items():
        for deg in DEGRADATIONS:
            for k in range(per_combo):
                f = facts(rng)
                lines, t, script = template(f)
                img = degrade(render(lines, script, rng), deg, rng)
                name = f"{tname}__{deg}{'' if per_combo == 1 else f'__{k}'}.pdf"
                img.convert("RGB").save(out / name, "PDF", resolution=DPI)
                truth[name] = {**t, "template": tname, "degradation": deg}
    (out / "truth.json").write_text(json.dumps(truth, ensure_ascii=False, indent=1), encoding="utf-8")
    return truth


if __name__ == "__main__":
    # Seed 2026 = the set used while tuning; any other seed = a fresh set to check on.
    t = build(Path(sys.argv[1]), seed=int(sys.argv[2]) if len(sys.argv) > 2 else 2026)
    print(f"{len(t)} documents written to {sys.argv[1]}")
