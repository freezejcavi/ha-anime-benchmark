from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


def normalize_title(value: str) -> str:
    folded = unicodedata.normalize("NFKD", value or "")
    folded = "".join(ch for ch in folded if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]+", " ", folded.casefold()).strip()


def _names(item: dict) -> list[str]:
    return [v for v in [item.get("canonical_title"), *(item.get("aliases") or [])] if isinstance(v, str)]


def _match(item: dict, kind: str, matched: str | None = None) -> dict:
    return {"tracked": True, "match_type": kind,
            "franchise_id": item["franchise_id"],
            "canonical_title": item.get("canonical_title"),
            "matched_title": matched or item.get("canonical_title")}


def _review(kind: str) -> dict:
    return {"tracked": False, "review_required": True, "match_type": kind}


@dataclass(slots=True)
class CatalogIndex:
    items: list[dict[str, Any]]
    excluded: list[dict[str, Any]] = field(default_factory=list)

    @classmethod
    def load(cls, path: Path) -> "CatalogIndex":
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("schema_version") != 1 or data.get("identity_schema_version") != 2:
            raise ValueError("Invalid anime identity registry schema")
        return cls(items=data["items"], excluded=data["excluded"])

    def match_titles(self, titles: list[str | None], anilist_id: int | None = None,
                     live_items: list[dict] | None = None) -> dict[str, Any]:
        probes = {normalize_title(t) for t in titles if t}
        probes.discard("")
        excluded_ids = {x["franchise_id"] for x in self.excluded}
        known = {x["franchise_id"]: x for x in self.items}
        by_id = [x for x in self.items if anilist_id is not None
                 and anilist_id in (x.get("anilist_ids") or [])]
        if len(by_id) == 1:
            return _match(by_id[0], "anilist_id")
        if len(by_id) > 1:
            return _review("ambiguous_id")
        if not probes:
            return {"tracked": False, "match_type": "none"}

        exact: dict[str, tuple[dict, str]] = {}
        prefix = set()
        for item in self.items:
            for name in _names(item):
                n = normalize_title(name)
                if n in probes:
                    exact[item["franchise_id"]] = (item, name)
                elif len(n) >= 8 and len(n.split()) >= 2 and any(
                    p.startswith(n + " ") or n.startswith(p + " ") for p in probes
                ):
                    prefix.add(item["franchise_id"])

        # Only exact franchise titles from animated queue rows can add live
        # identity. Known non-anime franchises never enter the match set.
        # Generic content titles such as "Season 1" are not identity evidence.
        # The feed currently exposes medium, not animation_origin.
        live_conflict = False
        for row in live_items or []:
            fid = row.get("franchise_id")
            name = row.get("franchise_title")
            if not fid or not name or normalize_title(name) not in probes:
                continue
            if row.get("medium") != "animation" or fid in excluded_ids:
                if fid not in known:
                    live_conflict = True
                continue
            if fid in known:
                exact.setdefault(fid, (known[fid], name))
            else:
                exact.setdefault(fid, ({"franchise_id": fid, "canonical_title": name}, name))

        # Exact cross-media names are blocked for manual review: the writer
        # still matches exact franchise aliases globally.
        collision = live_conflict or any(
            normalize_title(n) in probes for item in self.excluded for n in _names(item)
        )
        if len(exact) > 1 or collision:
            return _review("ambiguous_exact" if len(exact) > 1 else "cross_media_exact")
        if exact:
            item, name = next(iter(exact.values()))
            return _match(item, "exact", name)
        if prefix:
            return _review("franchise_prefix")
        return {"tracked": False, "match_type": "none"}

    def match_media(self, media: dict[str, Any], live_items: list[dict] | None = None) -> dict[str, Any]:
        title = media.get("title") or {}
        return self.match_titles([title.get("english"), title.get("romaji"), title.get("native")],
                                 media.get("id"), live_items)
