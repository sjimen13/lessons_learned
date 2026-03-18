import hashlib
import json
import re
import shutil
from pathlib import Path

import openpyxl as xl
from openpyxl.utils import get_column_letter

from extract.chapters import CHAPTERS
from extract.models.image_info import ImageInfo
from extract.models.lesson import Lesson

SHEET_PATTERN = re.compile(r"^Ficha (\d{2})-(\d+)$")

BASE = Path(__file__).parent
EXCEL_PATH = BASE / "lessons.xlsx"
DATA_DIR = BASE.parent / "data"
IMAGES_DIR = DATA_DIR / "images"

# Section header keywords
_SEC_PROBLEMA = "PROBLEMA"
_SEC_CAUSAS = "CAUSAS"
_SEC_MANDAMIENTO = "MANDAMIENTO"
# "COMO" (no accent) covers typos like "COMO?" in some sheets
_SEC_COMO = ("CÓMO", "COMO")

# MD5 hashes of company logo images that appear on every sheet — skip these
_LOGO_HASHES: frozenset[str] = frozenset(
    {
        "270f2684f21aba0809136ace5f229bb8",  # SGS ISO 9001 logo (jpeg, anchor I2)
        "2bd06ef10f42eed747deae678ca0f8d0",  # SGS ISO 9001 logo variant (jpeg, anchor I2)
        "5399a986b98b18cc438c0a98d272dc34",  # company tiff logo (anchor C4)
        "980635b47d3038a5f07984703c233572",  # company tiff logo variant (anchor C4)
    }
)

# Columns to scan for each section header (1-based, in priority order)
_PROB_COLS = [4, 3]  # D then C
_CAUS_COLS = [8, 7]  # H then G
_MAND_COLS = [4, 3]  # D then C
_COMO_COLS = [4, 3]  # D then C


# ── Header row (OBRA / AÑO / LECCIÓN / TÍTULO) ───────────────────────────────

_HEADER_FIELDS = {"OBRA", "AÑO", "LECCIÓN", "TÍTULO"}


def _find_header_row(ws) -> tuple[int, dict[str, str]]:
    """Scan rows 13-15 for field headers. Return (data_row, col_map)."""
    for row_num in (13, 14, 15):
        col_map: dict[str, str] = {}
        for cell in ws[row_num]:
            if cell.value and str(cell.value).strip() in _HEADER_FIELDS:
                col_map[str(cell.value).strip()] = get_column_letter(cell.column)
        if len(col_map) >= 3:
            return row_num + 1, col_map
    return 14, {"OBRA": "F", "AÑO": "G", "LECCIÓN": "H", "TÍTULO": "I"}


# ── Section detection (PROBLEMA / CAUSAS / MANDAMIENTO / ¿CÓMO?) ─────────────


def _find_section_rows(ws) -> dict[str, tuple[int, int] | None]:
    """
    Scan rows 18-75 to find where each section header lives.
    Checks multiple candidate columns per section (e.g. D then C for PROBLEMA)
    to handle sheets that use non-standard column layouts.
    Returns {section: (row, col)} or None if not found.
    """
    sections: dict[str, tuple[int, int] | None] = {
        "PROBLEMA": None,
        "CAUSAS": None,
        "MANDAMIENTO": None,
        "COMO": None,
    }
    candidates = [
        ("PROBLEMA", _PROB_COLS, lambda v: _SEC_PROBLEMA in v),
        ("CAUSAS", _CAUS_COLS, lambda v: _SEC_CAUSAS in v),
        ("MANDAMIENTO", _MAND_COLS, lambda v: _SEC_MANDAMIENTO in v),
        ("COMO", _COMO_COLS, lambda v: any(k in v for k in _SEC_COMO)),
    ]
    for row in range(18, 76):
        for key, cols, test in candidates:
            if sections[key] is not None:
                continue
            for col in cols:
                val = str(ws.cell(row=row, column=col).value or "").strip()
                if test(val):
                    sections[key] = (row, col)
                    break
    return sections


def _read_col_range(ws, col: int, start: int, end: int) -> list[str]:
    """Read non-empty text from a single column between two row numbers (exclusive)."""
    lines = []
    for row in range(start, end):
        val = str(ws.cell(row=row, column=col).value or "").strip()
        if val:
            lines.append(val)
    return lines


# ── Main lesson extractor ─────────────────────────────────────────────────────


def _extract_lesson(ws, sheet_name: str) -> Lesson:
    match = SHEET_PATTERN.match(sheet_name)
    assert match is not None
    chapter_id = match.group(1)
    # Authoritative leccion comes from the sheet name, not from a cell.
    # Preserve the original number as written (e.g. "04-01" stays "04-01").
    leccion = f"{match.group(1)}-{match.group(2)}"

    # ── Metadata row (obra / año / título) ────────────────────────────────────
    data_row, col_map = _find_header_row(ws)

    def cell(field: str) -> str:
        col = col_map.get(field, "")
        return str(ws[f"{col}{data_row}"].value or "").strip() if col else ""

    obra = cell("OBRA").replace("\n", " ").strip()
    año = cell("AÑO").replace("\n", " ").strip()
    titulo = cell("TÍTULO").replace("\n", " ").strip()

    # ── Section content ───────────────────────────────────────────────────────
    sec = _find_section_rows(ws)

    # Unpack (row, col) pairs; fall back to sensible defaults if not found
    prob_row, prob_col = sec["PROBLEMA"] or (38, 4)
    caus_row, caus_col = sec["CAUSAS"] or (38, 8)
    mand_row, mand_col = sec["MANDAMIENTO"] or (47, 4)
    como_row, como_col = sec["COMO"] or (51, 4)

    prob_start = prob_row + 1
    caus_start = caus_row + 1
    mand_start = mand_row + 1
    como_start = como_row + 1

    # End boundaries: stop before the next section header row
    prob_end = mand_row  # problema ends just before MANDAMIENTO
    caus_end = mand_row  # causas same boundary
    mand_end = como_row  # mandamiento ends just before ¿CÓMO?
    como_end = como_start + 12

    problema = _read_col_range(ws, prob_col, prob_start, prob_end)
    causas = _read_col_range(ws, caus_col, caus_start, caus_end)
    mandamiento = " ".join(_read_col_range(ws, mand_col, mand_start, mand_end))
    como = " ".join(_read_col_range(ws, como_col, como_start, como_end))

    return Lesson(
        obra=obra,
        año=año,
        leccion=leccion,
        titulo=titulo,
        problema=problema,
        causas=causas,
        mandamiento=mandamiento,
        como=como,
        chapter=CHAPTERS.get(chapter_id),
    )


# ── Image extractor ───────────────────────────────────────────────────────────


def _extract_images(ws, leccion: str) -> list[ImageInfo]:
    IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    images = []
    seq = 0
    for img in ws._images:
        seq += 1  # always count original position
        fmt = getattr(img, "format", None) or "png"
        raw = img._data()
        if hashlib.md5(raw).hexdigest() in _LOGO_HASHES:
            continue  # skip company logo, but keep seq position
        filename = f"{leccion}_{seq}.{fmt}"
        (IMAGES_DIR / filename).write_bytes(raw)
        try:
            f = img.anchor._from
            anchor = f"{get_column_letter(f.col + 1)}{f.row + 1}"
        except Exception:
            anchor = None
        images.append(ImageInfo(filename=filename, seq=seq, anchor=anchor, format=fmt))
    return images


# ── Orchestrator ──────────────────────────────────────────────────────────────


def extract_all() -> list[Lesson]:
    # Always start with a clean images directory to avoid stale files
    if IMAGES_DIR.exists():
        shutil.rmtree(IMAGES_DIR)
    IMAGES_DIR.mkdir(parents=True)

    wb = xl.load_workbook(EXCEL_PATH)
    lessons: list[Lesson] = []
    errors: list[str] = []

    for ws in wb.worksheets:
        if not SHEET_PATTERN.match(ws.title):
            continue
        try:
            lesson = _extract_lesson(ws, ws.title)
            if not lesson.titulo:
                continue  # skip blank sheets
            lesson.images = _extract_images(ws, lesson.leccion)
            lessons.append(lesson)
        except Exception as e:
            errors.append(f"{ws.title}: {e}")

    if errors:
        print(f"\n{len(errors)} sheets failed:")
        for err in errors:
            print(f"  {err}")

    print(
        f"Extracted {len(lessons)} lessons, {sum(len(l.images) for l in lessons)} images"
    )
    return lessons


if __name__ == "__main__":
    lessons = extract_all()
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    out = DATA_DIR / "lessons.json"
    out.write_text(
        json.dumps([l.model_dump() for l in lessons], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"Saved → {out}")
