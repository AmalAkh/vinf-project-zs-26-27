# Aircraft Search

A small web-crawling and information-retrieval project for collecting aircraft pages, extracting their content, building a text index, and searching the indexed pages.

## Setup

Use Python 3 and install the listed dependencies:

```bash
python -m pip install -r requirements.txt
```

## Basic workflow

Run the crawler to collect pages, then extract the saved data:

```bash
python scripts/crawling.py
python scripts/extraction.py
```

Build an index and start an interactive search session:

```bash
python scripts/indexing.py
python scripts/search.py
```

The scripts read and write files under `data/`. The indexing script currently points to a local Spark output directory; update that input path in `scripts/indexing.py` to match your dataset before running it.

## Project layout

- `src/crawling/` — page collection
- `src/extraction/` — page parsing and field extraction
- `src/indexing/` — tokenization and text indexing
- `src/search/` — search and ranking
- `scripts/` — command-line entry points and data-processing jobs
- `lucene/` — optional PyLucene implementation and Docker setup
