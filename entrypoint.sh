#!/bin/sh
set -e

echo "[startup] Running database migrations..."
python -m alembic upgrade head

echo "[startup] Checking Elasticsearch index..."
python - <<'PYEOF'
import os, sys, subprocess

es_url = os.environ.get("ES_URL", "http://elasticsearch:9200")

try:
    from elasticsearch import Elasticsearch
    es = Elasticsearch(es_url)
    count = es.count(index="passages")["count"]
    if count > 0:
        print(f"[startup] passages index OK ({count} docs)")
        sys.exit(0)
    print("[startup] passages index empty — rebuilding...")
except Exception as e:
    print(f"[startup] passages index missing — rebuilding... ({e})")
    # fall through to rebuild

if os.path.exists("/app/data/raw/ganjoor.db"):
    print("[startup] using ganjoor corpus")
    subprocess.run(
        ["python", "-m", "pipeline.build_index",
         "--source", "ganjoor", "--layer", "classical_poetry"],
        check=True,
    )
elif os.path.exists("/app/data/corpus/fa_corpus.txt"):
    print("[startup] ganjoor.db not found, using wiki corpus")
    subprocess.run(
        ["python", "-m", "pipeline.build_index",
         "--source", "wiki", "--layer", "modern_standard"],
        check=True,
    )
else:
    print("[startup] no corpus data found, skipping index build")
PYEOF

echo "[startup] Starting API..."
exec python -m uvicorn api.main:app --host 0.0.0.0 --port "${PORT:-47291}"
