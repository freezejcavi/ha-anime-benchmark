from __future__ import annotations

"""Offline identity and runtime regression, no HA, network or real writes."""
import asyncio
import sys
import types
from pathlib import Path
from unittest.mock import AsyncMock

root = Path(__file__).resolve().parents[1]
package = root / "custom_components" / "anime_benchmark"
# Import the pure runtime modules without executing the HA integration entry point.
pkg = types.ModuleType("anime_benchmark")
pkg.__path__ = [str(package)]
sys.modules[pkg.__name__] = pkg
aiohttp = types.ModuleType("aiohttp")
aiohttp.ClientSession = object
sys.modules["aiohttp"] = aiohttp

from anime_benchmark.anilist import AniListResult
from anime_benchmark.catalog import CatalogIndex
from anime_benchmark.runtime import BenchmarkRuntime
from anime_benchmark.v2_model import AffinityV2Catalog

catalog = CatalogIndex.load(package / "catalog_index.json")
model = AffinityV2Catalog.load(package / "affinity_v2_snapshot.json")

def media(title, id=900000001, tags=None):
    return AniListResult({"id": id, "title": {"english": title}, "format": "TV",
        "countryOfOrigin": "JP", "genres": ["Action", "Fantasy"],
        "tags": [{"name": "Isekai", "rank": 90}] if tags is None else tags})

new = media("Suicide Squad ISEKAI")
assert catalog.match_media(new.raw) == {"tracked": False, "match_type": "none"}
assert catalog.match_media(media("Suicide Squad").raw)["review_required"]
assert catalog.match_media(media("The Suicide Squad").raw)["review_required"]
for title in ("Solo Leveling", "Overgeared", "Magical Explorer"):
    match = catalog.match_media(media(title).raw)
    assert match["tracked"] and model.score_for(match["franchise_id"]) is not None, title
assert catalog.match_media(media("That Time I Got Reincarnated as a Slime Season 2").raw)["review_required"]
assert catalog.match_media(media("Farming Life in Another World").raw)["match_type"] == "none"
known = next(x for x in catalog.items if x["anilist_ids"])
assert catalog.match_media(media("Completely Different Alias", known["anilist_ids"][0]).raw)["franchise_id"] == known["franchise_id"]
duplicate = CatalogIndex([{"franchise_id": "a", "canonical_title": "Same Name", "aliases": [], "anilist_ids": [123]},
                          {"franchise_id": "b", "canonical_title": "Same Name", "aliases": [], "anilist_ids": [123]}])
assert duplicate.match_media(media("Same Name").raw)["match_type"] == "ambiguous_exact"
assert duplicate.match_media(media("Different", 123).raw)["match_type"] == "ambiguous_id"
nonanime = next(x for x in catalog.excluded if x["canonical_title"] == "Suicide Squad")
live = [{"franchise_id": nonanime["franchise_id"], "franchise_title": "Suicide Squad",
         "content_title": "Suicide Squad ISEKAI", "medium": "live_action", "affinity_v2": 62.2}]
assert catalog.match_media(new.raw, live)["match_type"] == "none"
assert not catalog.match_media(media("Season 1").raw, [
    {"franchise_id": "fresh", "franchise_title": "Another Anime", "content_title": "Season 1",
     "medium": "animation", "affinity_v2": 77}])["tracked"]

async def exercise():
    rows = list(live)
    client = types.SimpleNamespace(get_by_id=AsyncMock(return_value=new),
                                  search_candidates=AsyncMock(return_value=[new, media("Solo Leveling", 2)]))
    writer = types.SimpleNamespace(configured=True,
        submit_later=AsyncMock(return_value={"transaction_id": "offline-only", "path": "mock"}))
    runtime = BenchmarkRuntime(client, model, catalog, writer,
        live_items_getter=lambda: rows,
        live_score_getter=lambda fid: next((x["affinity_v2"] for x in rows if x["franchise_id"] == fid), None))
    await runtime.search("Suicide")
    assert len(runtime.candidates) == 2 and runtime.candidates[0]["rating"] is not None
    assert runtime.candidates[0]["score_status"] == "provisional"
    client.search_candidates.return_value = [new, media(new.title, 3)]
    await runtime.search(new.title)
    assert len(runtime.candidates) == 2 and runtime.phase == "awaiting_selection"
    await runtime.search(new.title, new.raw["id"])
    assert runtime.result["catalog"]["match_type"] == "none"
    assert runtime.result["score_status"] == "provisional"
    assert runtime.result["rating"] != 62.2
    await runtime.add_later(new.raw["id"])
    assert writer.submit_later.await_count == 1 and runtime.result["queue_status"] == "submitted"
    rows.append({"franchise_id": "fresh", "franchise_title": new.title,
                 "medium": "animation", "affinity_v2": 71.2})
    runtime.refresh_live()
    assert runtime.result["catalog"]["tracked"]
    assert runtime.result["rating"] == 71.2 and runtime.result["score_source"] == "live_ha_feed"
    assert runtime.result["range_min"] is None
    await runtime.add_later(new.raw["id"])
    assert writer.submit_later.await_count == 1 and runtime.error
    client.get_by_id.return_value = media("Suicide Squad")
    await runtime.add_later(new.raw["id"])
    assert writer.submit_later.await_count == 1 and runtime.error
    client.get_by_id.return_value = media("That Time I Got Reincarnated as a Slime Season 2")
    await runtime.search("Slime", new.raw["id"])
    assert runtime.result["score_status"] == "identity_review" and runtime.result["rating"] is None
    await runtime.add_later(new.raw["id"])
    assert writer.submit_later.await_count == 1 and runtime.error
    client.get_by_id.return_value = media("The Apothecary Diaries")
    await runtime.search("Apothecary", new.raw["id"])
    assert runtime.result["score_status"] == "tracked_unscored" and runtime.result["rating"] is None
    client.get_by_id.return_value = media("Unknown New Anime With No Tags", tags=[])
    await runtime.search("New", new.raw["id"])
    assert runtime.result["score_status"] == "insufficient_taxonomy" and runtime.result["rating"] is None

asyncio.run(exercise())
print("PASS identity: mixed media, current catalog, ID, ambiguity, candidates, live refresh, mock Later guard, legitimate NULL")
