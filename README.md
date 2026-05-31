# Stemma

**An open, language-agnostic platform for morphological word-formation analysis.**

Stemma works with the building blocks of words — stems, affixes, and combinations — to generate the full family of forms a language can produce from a given input. It combines two complementary approaches: hand-curated, linguist-verified word-formation rules, and unsupervised learning from large text corpora with semantic scoring to judge plausibility. The same morpheme-level representation powers a corpus search engine that retrieves passages by word structure rather than exact spelling.

Persian is the reference implementation. The linguistic knowledge is packaged as a swappable rule pack, making the system extensible to other languages without changing the core engine.

This repository is a proof-of-concept prototype. It includes a starter rule set, a working machine-learning step for morpheme segmentation, a hand-curated set of verified verb stems, and a Dockerised web application.

---

## What it does

Every Persian verb has two stems — a **present stem** and a **past stem**. Stemma attaches documented derivational suffixes to these stems to generate the word-formation family. For example, from *نوشتن* (*neweštán*, "to write"):

| Stem | Suffix | Derived form | Role |
|------|--------|--------------|------|
| نویس (*newis*) | + نده (*-ande*) | نویسنده (*newisande*) | Agent noun — writer |
| نویس (*newis*) | + ندگی (*-andegi*) | نویسندگی (*newisandegi*) | Abstract noun — writing as profession |
| نوشت (*newešt*) | + ن (*-an*) | نوشتن (*neweštán*) | Infinitive |
| نوشت (*newešt*) | + نی (*-ani*) | نوشتنی (*neweštani*) | Gerundive — worth writing |
| نوشت (*newešt*) | + ه (*-e*) | نوشته (*newešte*) | Past participle |

Each derived form is scored using corpus evidence from Ganjoor (~80k unique Persian tokens) and affix productivity ratings from the documented rule base. Semantic scoring via multilingual embeddings is part of the full project release.

The corpus search surface indexes passages at the morpheme level, supporting suffix and affix search, KWIC evidence, word attestation, and structured construction patterns such as *noun + present stem*.

---

## Data

| File | Description |
|------|-------------|
| `data/infinitives_latin.json` | Curated Latin transliterations for verb infinitives (Kazem-verified) |
| `data/construction_lexicon.json` | Nouns, adjectives, and prefixes for construction search |
| `data/compound_nouns.json` | Compound noun lexicon used by the annotator |
| `data/poet_centuries.json` | Century metadata for Ganjoor poets, used to date indexed passages |
| Ganjoor SQLite (`data/raw/ganjoor.db`) | Classical Persian poetry corpus — primary data source, downloaded manually |

The corpus index is built locally by the pipeline and is not committed to the repository.

---

## Setup

### Prerequisites

- Python 3.11+
- Node.js 20+
- Docker (optional, recommended)

### With Docker

```bash
make docker-build
make docker-up
```

Open `http://localhost:47291` once services are healthy. The Ganjoor database (`data/raw/ganjoor.db`) must be present before starting — see step 2 of the local setup below.

### Without Docker

**1. Install dependencies**

```bash
python3 -m venv .venv
make install
make frontend-install
```

**2. Download Ganjoor**

The primary corpus is the Ganjoor classical poetry database. Download the SQLite dump from [github.com/ganjoor/desktop/releases](https://github.com/ganjoor/desktop/releases) and place it at `data/raw/ganjoor.db`.

**3. Build the corpus search index**

```bash
python -m pipeline.build_index --source ganjoor --layer classical_poetry
```

**4. Start the servers**

```bash
make api           # terminal 1 → http://localhost:47291
make frontend-dev  # terminal 2 → http://localhost:5173
```

**Optional: construction search enrichment**

```bash
make enrich-index
```

Or rebuild with token annotation:

```bash
make build-index-ganjoor-annotated
```

With a Hazm POS model:

```bash
make enrich-index ANNOTATOR_PROVIDER=hazm POS_MODEL=/path/to/hazm-pos.model
```

**Optional: additional corpus layers**

```bash
# Classical prose (streams from HuggingFace — no manual download needed)
python -m pipeline.build_index --source wikisource --layer classical_prose

# Modern news (expects data/raw/miras/)
python -m pipeline.build_index --source miras --layer modern_news
```

### Production build

```bash
make build   # compiles React into frontend/dist/
make api     # FastAPI serves everything at http://localhost:47291
```

---

## Makefile targets

| Target | Description |
|--------|-------------|
| `make install` | Install Python dependencies into `.venv` |
| `make frontend-install` | Install Node dependencies |
| `make api` | Start FastAPI on port 47291 (with auto-reload) |
| `make frontend-dev` | Start Vite dev server on port 5173 |
| `make build` | Build the React app for production |
| `make docker-build` | Build the Docker image |
| `make docker-up` | Start all services with Docker Compose |
| `make docker-down` | Stop Docker Compose services |
| `make db-migrate` | Run pending Alembic migrations |
| `make db-reset` | Drop and recreate the database (destructive) |
| `make build-index-ganjoor` | Index Ganjoor passages into Elasticsearch |
| `make build-index-ganjoor-annotated` | Same, with token/POS annotation |
| `make enrich-index` | Add token annotations to an existing index |

---

## License

Licensed under the **European Union Public Licence v. 1.2** (EUPL-1.2).
See [LICENSE](LICENSE) for the full text · https://eupl.eu/1.2/en/
