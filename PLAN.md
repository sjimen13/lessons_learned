# Plan: Lessons Learned — Extraction, Storage & Semantic Search

## Context

The Excel file `lessons.xlsx` contains **119 worksheets** across **18 chapters** (construction topics). Each lesson is a separate worksheet named `Ficha XX-N` and contains structured fields. After extraction, **111 valid lessons** and **463 content images** are produced.

---

## Phase 1 — Extraction ✅ DONE

**Goal:** Extract all lessons into validated Pydantic `Lesson` objects and save images.

### What was built

**`extract/extract_openpyxl.py`** — single file that handles both lesson text and images.

#### Key design decisions

| Decision | Reason |
|----------|--------|
| `leccion` derived from sheet name (`Ficha XX-N`), not cell H14 | H14 contained typos and dates in some sheets |
| Dynamic section detection (`_find_section_rows`) scans rows 18-75 | Section headers shift between rows 21-52 depending on template version |
| Multiple candidate columns per section (`_PROB_COLS = [4,3]`) | Some sheets use column C instead of D; CAUSAS uses G instead of H |
| Images dir wiped with `shutil.rmtree` before each run | Prevents stale files accumulating across runs |
| `seq` uses original Excel position even when logos are skipped | Preserves traceability — gaps in seq mean logos were at those positions |
| MD5 hash blocklist (`_LOGO_HASHES`) for company logos | 4 logo variants (2 jpeg + 2 tiff) appeared on every sheet — 169 images filtered out |

#### Sheet layout variations handled

| Variant | Affected sheets | Fix |
|---------|----------------|-----|
| Headers at row 13 (standard) | Most sheets | Default scan range |
| Headers at row 14 or 15 | ~15 sheets | `_find_header_row` tries rows 13, 14, 15 |
| PROBLEMA/MANDAMIENTO/CÓMO in column C | Ficha 00-11, 18-1 | `_PROB_COLS = [4, 3]` |
| CAUSAS in column G instead of H | Ficha 00-11 | `_CAUS_COLS = [8, 7]` |
| Leccion/Titulo columns shifted (I/J instead of H/I) | Ficha 08-6/7/8 | Dynamic `col_map` from header scan |
| `COMO?` spelled without accent | Ficha 08-7, 08-8 | `_SEC_COMO = ("CÓMO", "COMO")` |
| Content in column C for mandamiento/como | Ficha 04-01 | `_MAND_COLS = [4, 3]` |
| Sections start at row 21 | Ficha 04-01 | Scan starts at row 18 |
| Completely empty content | Ficha 00-11 (partial), 03-13 | Accepted as-is (source data incomplete) |

#### Output

- `data/lessons.json` — 111 lessons with all fields + image metadata
- `data/images/` — 463 content images, named `{leccion}_{seq}.{ext}`

#### Image naming

```
data/images/{leccion}_{seq}.{ext}
```

- `leccion` is the sheet name suffix: `"00-1"`, `"04-01"`, `"03-5"`
- `seq` is the **original Excel position** (gaps = logo was at that position)
- `ext` is the format returned by openpyxl: `jpeg`, `png`, `tiff`

Examples: `00-1_1.jpeg`, `04-01_2.jpeg` (seq=2 means pos 1 was a logo), `03-5_3.png`

#### Dependencies added

```bash
uv add Pillow   # required for openpyxl image extraction
```

---

## Phase 2 — Relational Database (SQLite)

**Goal:** Store lessons in a structured relational DB for filtering, joins, and reporting.

### Schema

```
chapters
  id        TEXT PRIMARY KEY   -- "00" .. "21"
  name      TEXT               -- "DISEÑOS", "ESTRUCTURA", ...

lessons
  id            INTEGER PRIMARY KEY AUTOINCREMENT
  leccion       TEXT UNIQUE    -- "00-1", "04-01" (as extracted from sheet name)
  obra          TEXT
  año           TEXT
  titulo        TEXT
  mandamiento   TEXT
  como          TEXT
  chapter_id    TEXT REFERENCES chapters(id)

lesson_problems
  id         INTEGER PRIMARY KEY AUTOINCREMENT
  lesson_id  INTEGER REFERENCES lessons(id)
  text       TEXT

lesson_causes
  id         INTEGER PRIMARY KEY AUTOINCREMENT
  lesson_id  INTEGER REFERENCES lessons(id)
  text       TEXT

lesson_images
  id         INTEGER PRIMARY KEY AUTOINCREMENT
  lesson_id  INTEGER REFERENCES lessons(id)
  filename   TEXT       -- "00-1_1.jpeg"  (path: data/images/{filename})
  seq        INTEGER    -- original Excel position (gaps = logo skipped)
  anchor     TEXT       -- Excel cell anchor, e.g. "D20"
  format     TEXT       -- "png", "jpeg", "tiff"
```

> **Joining images to lessons:** `SELECT * FROM lesson_images WHERE lesson_id = ?`
> **Or by filename prefix:** `filename LIKE '{leccion}_%'`

### Tasks

- [ ] **2.1 — Add dependencies**
  ```bash
  uv add sqlalchemy alembic
  ```

- [ ] **2.2 — Create SQLAlchemy ORM models**
  Mirror the schema above in `db/models.py`. Use `sqlite:///data/lessons.db`.

- [ ] **2.3 — Initialize Alembic and generate initial migration**

- [ ] **2.4 — Write `db/seed.py`**
  Load `data/lessons.json` and insert all chapters, lessons, problems, causes, and images.

- [ ] **2.5 — Verify with queries**
  Lessons by chapter, lessons by year, all images for a lesson.

---

## Phase 3 — Vector Database (Semantic Search)

**Goal:** Embed lessons and store vectors for semantic retrieval using natural language queries.

### Embedding strategy

Combine fields into a single text document per lesson:
```
Título: {titulo}
Problema: {problema joined with ". "}
Causas: {causas joined with ". "}
Mandamiento: {mandamiento}
Cómo: {como}
```

### Stack

| Component | Choice | Rationale |
|-----------|--------|-----------|
| Embedding model | `paraphrase-multilingual-mpnet-base-v2` (sentence-transformers) | Spanish content, works fully offline |
| Alternative | `text-embedding-3-small` (OpenAI) | Higher quality, requires API key |
| Vector store | **ChromaDB** | Local, no server, easy to swap later |
| Orchestration | **LangChain** | Handles embedding + retrieval chain |

### Tasks

- [ ] **3.1 — Add dependencies**
  ```bash
  uv add chromadb langchain langchain-community sentence-transformers
  # or: uv add openai langchain-openai
  ```

- [ ] **3.2 — Build `vector/embed.py`**
  Load `data/lessons.json`, build `Document` objects:
  - `page_content` = combined text
  - `metadata` = `{leccion, obra, año, chapter_id, chapter_name}`

- [ ] **3.3 — Embed and persist**
  `Chroma.from_documents()` → `data/chroma/`

- [ ] **3.4 — Build `vector/retriever.py`**
  Expose `search(query: str, k: int = 5) -> list[Document]`.

- [ ] **3.5 — Test with Spanish queries**
  - `"problemas con impermeabilización de cubiertas"`
  - `"errores en instalaciones eléctricas"`
  - `"fallas en fundaciones"`

---

## Phase 4 — RAG Query Interface

**Goal:** Combine relational + vector retrieval into a usable CLI interface.

### Tasks

- [ ] **4.1 — Build RAG chain**
  LangChain `LCEL` pipeline: `query → vector search → top-k lessons → LLM → answer`

- [ ] **4.2 — Add metadata filtering**
  Filter by chapter or year using ChromaDB `where` clauses before semantic search.

- [ ] **4.3 — CLI entry point in `main.py`**
  ```bash
  python main.py query "¿Cuáles son los problemas más comunes en fundaciones?"
  ```

---

## Folder Structure (end state)

```
├── extract/
│   ├── extract_openpyxl.py     # ✅ Extraction — lessons + images (Phase 1)
│   ├── lessons.xlsx            # Source Excel file
│   ├── models/
│   │   ├── lesson.py           # ✅ Pydantic Lesson model
│   │   ├── chapter.py          # ✅ Pydantic Chapter model
│   │   └── image_info.py       # ✅ Pydantic ImageInfo model
│   └── chapters.py             # ✅ Chapter lookup dict
├── db/
│   ├── models.py               # SQLAlchemy ORM models
│   ├── seed.py                 # Loads JSON → SQLite
│   └── migrations/             # Alembic migrations
├── vector/
│   ├── embed.py                # Creates + persists ChromaDB index
│   └── retriever.py            # search() function
├── data/
│   ├── lessons.json            # ✅ 111 lessons + image metadata
│   ├── lessons.db              # SQLite database
│   ├── images/                 # ✅ 463 content images → {leccion}_{seq}.{ext}
│   └── chroma/                 # ChromaDB persisted index
└── main.py                     # CLI entry point
```

---

## Execution Order

```
Phase 1 ✅ → Phase 2 → Phase 3 → Phase 4
                ↑           ↑
           (parallel once Phase 1 is done)
```

Phase 2 and 3 can be developed in parallel — both read from `data/lessons.json`.
Phase 4 depends on Phase 3.
