"""Record the author profiles behind one real map for local verification.

python scripts/record_scope.py T11147 I887064364 tests/fixtures/uva_misinfo.json.gz
Reads OPENALEX_API_KEY from .streamlit/secrets.toml.
"""

import gzip
import json
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from epistemap.openalex import OpenAlex  # noqa: E402

secrets = ROOT / ".streamlit" / "secrets.toml"
key = (
    tomllib.loads(secrets.read_text(encoding="utf-8")).get("OPENALEX_API_KEY")
    if secrets.is_file()
    else None
)
if not key:
    raise SystemExit("Set OPENALEX_API_KEY in .streamlit/secrets.toml before recording a scope.")
topics, institution, out = sys.argv[1].split(","), sys.argv[2], sys.argv[3]
oa = OpenAlex(api_key=key)
count, authors = oa.authors_at(topics, institution)
with gzip.open(out, "wt", encoding="utf-8") as f:
    json.dump({"topics": topics, "institution": institution, "count": count, "authors": authors}, f)
print(f"{count} people, {len(authors)} records -> {out}; spent ${oa.spent_usd:.4f}")
