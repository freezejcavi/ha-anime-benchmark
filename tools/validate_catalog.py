from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
data = json.loads((ROOT / "custom_components/anime_benchmark/catalog_index.json").read_text())
assert data["schema_version"] == 1  # tracker drift-check consumer contract
assert data["identity_schema_version"] == 2
items, excluded = data["items"], data["excluded"]
assert len(items) >= 105
assert len(excluded) > 0
ids = [x["franchise_id"] for x in items + excluded]
assert len(ids) == len(set(ids))
for item in items + excluded:
    assert item["canonical_title"] and isinstance(item.get("aliases"), list)
for item in items:
    assert isinstance(item["anilist_ids"], list)
    assert all(isinstance(v, int) and v > 0 for v in item["anilist_ids"])
assert "Suicide Squad" not in {x["canonical_title"] for x in items}
assert "Suicide Squad" in {x["canonical_title"] for x in excluded}
print(f"PASS identity export: {len(items)} anime/donghua, {len(excluded)} excluded")
