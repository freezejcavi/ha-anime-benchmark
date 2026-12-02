# Architecture — Affinity V2 (v0.5.2)

## Runtime

`Dashboard card -> HA services -> AniList -> catalog identity -> live HA score / dated PROD snapshot / provisional NEW score -> rating sensor`

Supabase není součást runtime cesty. Vyhledávání a výběr kandidáta vyvolává uživatel; karta nevytváří další polling databáze.

## Model distribution

- `affinity_v2_snapshot.json`: datovaný kanonický PROD export skóre franšíz a schválených rank registrů (snapshot 2026-12-02, 256 franšíz, 255 skórovaných, jedna záměrně odložená).
- `catalog_index.json`: samostatný anime/donghua index (109 identit, 147 vyloučených pro ochranu před přesnou cross-media kolizí); V2 snapshot do něj nikdy nepřidává identity.
- `sensor.anime_tracker_home_feed`: aktuální skóre pro přesnou identitu v Active/Later/Waiting, bez nového dotazu na Supabase.
- `model_bundle.json`, `scorer.py` a export V1.4 jsou historická kompatibilita; současný runtime používá `AffinityV2Catalog` a nikoliv V1.4 scorer.

## Scoring contract

| Situace | Výsledek |
|---|---|
| TRACKED, přesná identita | Kanonické skóre z živého HA feedu, jinak datovaný V2 snapshot |
| REVIEW, přibližná nebo nejednoznačná shoda | Bez skóre; nepřebírá se hodnocení jiné franšízy |
| NEW, dostatek taxonomie | Podmíněný pre-watch proxy odhad s Arc=2 a rozsahem Arc=0..4 |
| NEW, chybí žánr nebo mapovaný subžánr | Bez skóre, `insufficient_taxonomy` |

V2 proxy používá schválené rank registry a váhy 10/40/50 (Genre/Subgenre/Story Arc). Story Arc není z AniList ověřený: střed je pouze podmíněný odhad, nikoliv kanonický V2 výsledek; interval není statistická míra spolehlivosti. NEW neobsahuje osobní user-rating adjustment. Důvěryhodný TRACKED výsledek nemusí být pre-watch odhad.

## AniList evidence

Žánry jsou omezené na schválený registr. V2 proxy mapuje pouze explicitně schválené tag aliasy v `TAG_TO_V2` s rank >= 60, vynechává adult/spoiler tagy a nedopočítává neznámou taxonomii. Cover, rok a formát slouží ke kontrole identity. Community score, popularita ani watch time nevstupují do skóre.

## Import + Later

`NEW -> immutable GitHub transaction -> tracker PROD writer -> Supabase`

HA re-fetchuje AniList záznam podle ID a neukládá databázové přihlašovací údaje. Importní payload obsahuje metadata, taxonomy signály a auditní `affinity-v2-prewatch-proxy` hodnoty. Potvrzení GitHub transakce neznamená potvrzený zápis do databáze. Kanonické skóre vzniká až v trackeru.

## Validation and release

`tools/validate_v2.py` kontroluje snapshot, referenční skóre, odložený titul, proxy, chybějící taxonomii a spoiler filtry. CI kontroluje také katalog, historický bundle, Python kompilaci, runtime slots a JavaScript. Před funkčním releasem obnov snapshot podle ověřeného PROD stavu a proveď odpovídající LIVE smoke test.

Release marker a manifest musí souhlasit; dokumentační změny nespouštějí nový release.

## Closure reconciliation (2026-12-02)

Původní V1.4 validation Issue #1 je SUPERSEDED / NOT PLANNED: požadavek porovnával verzi 0.1.x s modelem V1.4, zatímco 0.5.1 používá V2 read model a explicitní NEW proxy. Validate a Release workflow pro 0.5.1 prošly; HA mirror potvrzuje 0.5.1 a identické SHA pro runtime a V2 model. Nejde o tvrzení, že původní V1.4 validační batch byl proveden, ani o novou LIVE funkční acceptance. Nové V2 závady se evidují samostatně podle konkrétní evidence.

## Identity fix #7 (0.5.2)

Backend uses AniList ID, unique exact title/alias and exact animated live franchise titles. Prefix-only and ambiguous exact matches are REVIEW, not confirmed TRACKED; score and Later are blocked. Existing HA feed changes trigger backend re-evaluation of candidates/result, no additional polling. The frontend consumes that decision only. Known non-anime IDs are excluded; live feed currently has medium but no animation origin for previously unknown rows. Exact cross-media collisions stay manual to avoid unsafe writer matches. All previous V2 score values and rank registries retained, current snapshot refreshed; no PROD mutations. Offline identity/runtime and frontend tests run in Validate and Release. LIVE acceptance pending.
