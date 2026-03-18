# Extraction Script — Step by Step Explanation

## The Big Picture

Before diving into the parts, understand the whole job this script does:

> *"Open an Excel file with 119 sheets. For each sheet named like 'Ficha 03-5', read specific cells to build a structured lesson record, save any embedded images to disk, and finally write everything to a JSON file."*

Every function exists to serve one piece of that job.

---

## Part 1 — Imports and Constants

### Standard library imports

```python
import json   # converts Python objects ↔ JSON text
import re     # regular expressions (pattern matching)
from pathlib import Path  # modern file path handling
```

**`json`** — used at the very end to write `lessons.json`. Without it you'd have to format JSON by hand.

**`re`** — used to describe and detect sheet names like `"Ficha 03-5"` using a pattern.

**`Path`** — instead of fragile string concatenation (`"some/dir" + "/" + "file.txt"`), you write `Path("some/dir") / "file.txt"`. It also gives you `.mkdir()`, `.write_bytes()`, `.parent` and more.

### Third-party imports

```python
import openpyxl as xl                        # reads .xlsx files
from openpyxl.utils import get_column_letter # converts column 6 → "F"
```

**`get_column_letter(6)`** → `"F"`. Needed when openpyxl gives you a column as a number but you need the letter to build a cell address like `"F14"`.

### Your own project imports

```python
from extract.chapters import CHAPTERS        # dict: "03" → Chapter(id="03", name="ESTRUCTURA")
from extract.models.image_info import ImageInfo  # Pydantic model for one image
from extract.models.lesson import Lesson         # Pydantic model for one lesson
```

### Constants

```python
SHEET_PATTERN = re.compile(r"^Ficha (\d{2})-(\d+)$")
```

This is a **stencil** — compiled once and reused 119 times. Breaking it down:

| Piece | Meaning |
|-------|---------|
| `^Ficha ` | must start with "Ficha " |
| `(\d{2})` | captures exactly 2 digits → the **chapter ID** (e.g. `"03"`) |
| `-` | literal hyphen |
| `(\d+)` | captures 1+ digits → the lesson number |
| `$` | must end there |

Compiling it once as a constant is faster than recompiling on every loop iteration.

```python
BASE = Path(__file__).parent   # the extract/ folder, wherever the code lives
EXCEL_PATH = BASE / "lessons.xlsx"
DATA_DIR = BASE.parent / "data"
IMAGES_DIR = DATA_DIR / "images"
```

`__file__` is a Python special variable — the path to the current script. Using `.parent` makes the paths work on anyone's machine, not just yours.

---

## Part 2 — `_cell_lines()` — Reading a range of cells

```python
def _cell_lines(ws, cell_range: str) -> list[str]:
    lines = []
    for row in ws[cell_range]:
        for cell in row:
            val = str(cell.value).strip() if cell.value is not None else ""
            if val:
                lines.append(val)
    return lines
```

### Why the nested for loop?

When you ask `ws["D39:D47"]`, openpyxl returns a **tuple of rows**, and each row is a **tuple of cells**:

```
ws["D39:D47"] → ( (cell_D39,), (cell_D40,), ..., (cell_D47,) )
                   ^--- a row    ^--- one cell inside it
```

Even for a single-column range, you still have rows-of-cells. You must open each row, then each cell inside it.

### The safety checks

```python
val = str(cell.value).strip() if cell.value is not None else ""
```

`str(None)` would give you the string `"None"`, which you don't want. The `is not None` check avoids that. `.strip()` removes accidental whitespace from Excel cells.

```python
if val:
    lines.append(val)
```

An empty string is **falsy** in Python. This silently skips blank cells — the Pythonic way to filter out blanks.

---

## Part 3 — `_find_header_row()` — Handling inconsistent layouts

```python
_HEADER_FIELDS = {"OBRA", "AÑO", "LECCIÓN", "TÍTULO"}

def _find_header_row(ws) -> tuple[int, dict[str, str]]:
    for row_num in (13, 14, 15):
        row = ws[row_num]
        col_map: dict[str, str] = {}
        for cell in row:
            if cell.value and str(cell.value).strip() in _HEADER_FIELDS:
                col_map[str(cell.value).strip()] = get_column_letter(cell.column)
        if len(col_map) >= 3:
            return row_num + 1, col_map
    # Fallback: assume standard layout
    return 14, {"OBRA": "F", "AÑO": "G", "LECCIÓN": "H", "TÍTULO": "I"}
```

### Why does this function exist?

The Excel file was not perfectly consistent. Some sheets had headers at row 13, some at row 14, some at row 15. Some even had columns in different positions (e.g., `TÍTULO` in column J instead of I). Without this function, many sheets would silently give you wrong or empty data.

### How it works

It tries rows 13, 14, then 15. For each row, it scans every cell. When it finds a cell containing one of the 4 expected header names, it records which column that header is in:

```python
col_map["OBRA"]    = "F"
col_map["AÑO"]     = "G"
col_map["LECCIÓN"] = "H"
col_map["TÍTULO"]  = "I"
```

`get_column_letter(cell.column)` converts the column number (e.g. `6`) to the letter (`"F"`).

If at least 3 of the 4 headers are found → this is the header row. Return `row_num + 1` (the data row, right below the headers) and the `col_map`.

**The fallback** — if nothing is found in rows 13-15, assume the standard layout rather than crashing. This is **defensive programming**: always have a plan B.

### What it returns

A pair `(data_row, col_map)` — for example:
```python
(15, {"OBRA": "F", "AÑO": "G", "LECCIÓN": "H", "TÍTULO": "I"})
```

---

## Part 4 — `_extract_lesson()` — Reading one lesson sheet

```python
def _extract_lesson(ws, sheet_name: str) -> Lesson:
    chapter_id = SHEET_PATTERN.match(sheet_name).group(1)
    data_row, col_map = _find_header_row(ws)

    def cell(field: str) -> str:
        col = col_map.get(field, "")
        return str(ws[f"{col}{data_row}"].value or "").strip() if col else ""

    obra       = cell("OBRA")
    año        = cell("AÑO")
    leccion    = cell("LECCIÓN")
    titulo     = cell("TÍTULO")
    problema   = _cell_lines(ws, "D39:D47")
    causas     = _cell_lines(ws, "H39:H47")
    mandamiento = " ".join(_cell_lines(ws, "D48:D51"))
    como        = " ".join(_cell_lines(ws, "D52:D56"))

    return Lesson(...)
```

### Extracting the chapter ID

```python
chapter_id = SHEET_PATTERN.match(sheet_name).group(1)
```

For `"Ficha 03-5"`, `.group(1)` extracts the first capture group → `"03"`. This is then used to look up `CHAPTERS.get("03")` → `Chapter(id="03", name="ESTRUCTURA")`.

### Tuple unpacking

```python
data_row, col_map = _find_header_row(ws)
```

`_find_header_row` returns a pair. Python lets you **unpack** it into two named variables in one clean line.

### The inner `cell()` function — a closure

```python
def cell(field: str) -> str:
    col = col_map.get(field, "")
    return str(ws[f"{col}{data_row}"].value or "").strip() if col else ""
```

This is an **inner function** (a function defined inside another function). It can "see" the surrounding variables `col_map`, `data_row`, and `ws` without needing them passed as arguments — this is called a **closure**.

It exists to avoid repeating the same 3-step logic (look up column → build cell address → read and clean value) four times.

```python
col = col_map.get(field, "")       # e.g. "F"
ws[f"{col}{data_row}"].value       # e.g. ws["F15"].value
```

`dict.get(key, default)` is the safe way to look up a key — it returns `""` instead of raising a `KeyError` if the field wasn't found in the header scan.

### Lists vs joined strings

```python
problema    = _cell_lines(ws, "D39:D47")       # → list[str]  (bullet points)
causas      = _cell_lines(ws, "H39:H47")       # → list[str]  (bullet points)
mandamiento = " ".join(_cell_lines(ws, "D48:D51"))  # → str  (prose text)
como        = " ".join(_cell_lines(ws, "D52:D56"))  # → str  (prose text)
```

`problema` and `causas` stay as **lists** — each bullet point is a separate item, useful for chunking in RAG later.

`mandamiento` and `como` are **joined into a single string** because they are continuous prose. `" ".join(["line 1", "line 2"])` → `"line 1 line 2"`.

---

## Part 5 — `_extract_images()` — Saving embedded images

```python
def _extract_images(ws, leccion: str) -> list[ImageInfo]:
    IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    images = []
    for seq, img in enumerate(ws._images, start=1):
        fmt = getattr(img, "format", None) or "png"
        filename = f"{leccion}_{seq}.{fmt}"
        (IMAGES_DIR / filename).write_bytes(img._data())
        try:
            f = img.anchor._from
            anchor = f"{get_column_letter(f.col + 1)}{f.row + 1}"
        except Exception:
            anchor = None
        images.append(ImageInfo(filename=filename, seq=seq, anchor=anchor, format=fmt))
    return images
```

### `mkdir(parents=True, exist_ok=True)`

- `parents=True` — also creates any missing parent directories (e.g. if `data/` doesn't exist yet, create it too)
- `exist_ok=True` — don't crash if the folder already exists. Without this, running the script a second time would fail with `FileExistsError`

### `enumerate(ws._images, start=1)`

`enumerate` adds a counter to any iterable. `start=1` makes the first image get number `1` (not `0`), so filenames are `"05-2_1.png"`, `"05-2_2.png"` — more natural than starting at zero.

`ws._images` is openpyxl's internal list of embedded images. The leading underscore is a Python convention meaning "internal attribute, not part of the public API" — but it's the only reliable way to access embedded images with openpyxl.

### `getattr(img, "format", None) or "png"`

`getattr(object, "attribute", default)` safely reads an attribute that might not exist. It returns `None` instead of raising an `AttributeError`. The `or "png"` then falls back to PNG if the format is missing or empty.

Together: *"give me the format if it exists, otherwise assume PNG."*

### `write_bytes(img._data())`

`img._data()` returns the raw binary bytes of the image. `write_bytes()` saves those bytes to a file. Images are **binary data**, not text — using `write_text` would corrupt them.

### The anchor extraction

```python
try:
    f = img.anchor._from
    anchor = f"{get_column_letter(f.col + 1)}{f.row + 1}"
except Exception:
    anchor = None
```

The anchor tells you where in the sheet the image is placed (e.g., `"E20"`). `._from.col` and `._from.row` are **zero-based**, so `+1` converts to one-based numbers matching Excel's A1 notation.

The whole thing is in a `try/except` because the anchor object has a bug in its internal `__repr__` in some openpyxl versions — reading `str(img.anchor)` would crash. Reading `._from` directly works fine, but if anything fails we just store `None` and move on.

---

## Part 6 — `extract_all()` — The Orchestrator

```python
def extract_all() -> list[Lesson]:
    wb = xl.load_workbook(EXCEL_PATH)
    lessons: list[Lesson] = []
    errors: list[str] = []

    for ws in wb.worksheets:
        if not SHEET_PATTERN.match(ws.title):
            continue                          # skip non-lesson sheets
        try:
            lesson = _extract_lesson(ws, ws.title)
            if not lesson.leccion or not lesson.titulo:
                continue                      # skip blank sheets
            lesson.images = _extract_images(ws, lesson.leccion)
            lessons.append(lesson)
        except Exception as e:
            errors.append(f"{ws.title}: {e}")

    ...
    return lessons
```

This is the **coordinator** — it calls everything else in the right order.

### `continue` — jumping to the next iteration

`continue` immediately skips to the next loop iteration, ignoring all code below it for the current sheet. Used here instead of wrapping the logic in a big `if` block — the result is flatter, cleaner code.

### The error handling pattern — resilient batch processing

```python
try:
    ...
except Exception as e:
    errors.append(f"{ws.title}: {e}")
```

The philosophy: **one bad sheet should not crash the extraction of all 111 others**. Failures are collected and reported at the end.

| Without error handling | With this pattern |
|------------------------|-------------------|
| One bad sheet → zero output | One bad sheet → logged, 110 good lessons saved |

### The summary line

```python
print(f"Extracted {len(lessons)} lessons, {sum(len(l.images) for l in lessons)} images")
```

`sum(len(l.images) for l in lessons)` is a **generator expression** — it computes the total without building an intermediate list in memory. The Pythonic way to sum over a collection.

---

## Part 7 — `if __name__ == "__main__":`

```python
if __name__ == "__main__":
    lessons = extract_all()
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    out = DATA_DIR / "lessons.json"
    out.write_text(
        json.dumps([l.model_dump() for l in lessons], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"Saved → {out}")
```

### What `__name__` means

Python has a special variable called `__name__` in every file:
- When you **run** a file directly (`python -m extract.extract_openpyxl`) → `__name__` is `"__main__"`
- When another file **imports** it → `__name__` is the module name (e.g. `"extract.extract_openpyxl"`)

So this block **only executes when you run the file directly, never when it's imported**.

Without this guard, any file doing `from extract.extract_openpyxl import extract_all` would immediately trigger the full extraction and write files to disk — an unwanted side effect.

### `l.model_dump()`

Pydantic's method that converts a model instance into a plain Python dictionary. `json.dumps()` can't serialize Pydantic objects directly, but it can serialize dictionaries. This is the bridge between the two.

### `ensure_ascii=False`

Tells `json.dumps` to write Spanish characters (`AÑO`, `LECCIÓN`, `TÍTULO`) directly instead of escaping them as `\u00c3\u00b1`. Keeps the JSON human-readable.

### `indent=2`

Pretty-prints the JSON with 2-space indentation so you can open `lessons.json` in any editor and read it immediately.

---

## Complete Mental Model

```
python -m extract.extract_openpyxl
  │
  └─▶ if __name__ == "__main__"
        │
        └─▶ extract_all()                    ← the orchestrator
              │
              ├─▶ xl.load_workbook()         open lessons.xlsx
              │
              └─▶ for each worksheet:
                    │
                    ├─▶ SHEET_PATTERN        filter: only "Ficha XX-N" sheets
                    │
                    ├─▶ _extract_lesson()
                    │     ├─▶ _find_header_row()   where are OBRA/AÑO/etc?
                    │     ├─▶ cell()               read each header field
                    │     └─▶ _cell_lines()        read multi-line sections
                    │
                    └─▶ _extract_images()    save images → data/images/
        │
        └─▶ json.dumps() + write_text()      save data/lessons.json
```

## Key Python Concepts Used

| Concept | Where used | What it means |
|---------|-----------|---------------|
| `re.compile` | `SHEET_PATTERN` | Compile a pattern once, reuse many times |
| `Path` / `/` operator | All file paths | Safe, cross-platform path building |
| Nested for loop | `_cell_lines` | Rows contain cells — always two levels |
| `is not None` | `_cell_lines` | Avoid `str(None)` = `"None"` |
| `dict.get(key, default)` | `cell()` inner function | Safe key lookup without `KeyError` |
| Closure / inner function | `cell()` | Access outer variables without passing them |
| Tuple unpacking | `data_row, col_map = ...` | Split a returned pair into two names |
| `enumerate(start=1)` | `_extract_images` | Counter + item, starting from 1 |
| `getattr(obj, attr, default)` | image format | Safe attribute access |
| `try/except` in a loop | `extract_all` | Don't let one failure stop all others |
| `continue` | `extract_all` | Skip to next iteration cleanly |
| Generator expression | `sum(len(...) for ...)` | Sum without intermediate list |
| `__name__ == "__main__"` | bottom of file | Run as script but stay importable |
| `model_dump()` | JSON serialization | Pydantic → plain dict for `json.dumps` |
