# Anime Benchmark for Home Assistant

Samostatná Home Assistant custom integration pro rychlé ohodnocení anime podle osobního `profile-affinity` modelu.

## Cíl a aktuální verze 0.5.2

1. Do dashboard karty zadat celý nebo částečný název anime.
2. Načíst až 25 výsledků AniList GraphQL API, seřadit podle shody textu kdekoli v názvu a zobrazit 15 nejbližších kandidátů s V2 skóre / označeným odhadem.
3. Přesnou shodu rovnou ohodnotit; u nejasného názvu nechat uživatele vybrat správný titul.
4. Převést AniList genres/tags do lokálního taxonomy vstupu.
5. Pro TRACKED zobrazit kanonické V2 skóre z HA feedu nebo datovaného snapshotu; pro NEW vypočítat lokální předběžný V2 odhad, pokud je dostatek taxonomie.
6. Zobrazit cover, rating, zdroj skóre, případný interval odhadu, AniList odkaz, stav operace a krátký activity log.

Runtime cesta **nevolá Supabase**. Supabase je source of truth pro kanonický tracker a export V2 snapshotu. Zápisy + Later probíhají nepřímo přes GitHub transakce.

## Runtime architektura

`Dashboard card -> HA services -> AniList -> catalog identity -> live HA score / dated V2 snapshot / NEW V2 proxy -> rating sensor`

`affinity_v2_snapshot.json` obsahuje datované kanonické výsledky a schválené registry žánrů a subžánrů. Historický `model_bundle.json` (V1.4) zůstává kvůli kompatibilitě a historické validaci; V2 runtime jej ke skórování nepoužívá.

## Entity

- `text.anime_benchmark_title`
- `button.anime_benchmark_calculate`
- `sensor.anime_benchmark_rating`

## Instalace

1. HACS -> Custom repositories.
2. Přidej `https://github.com/freezejcavi/ha-anime-benchmark` jako **Integration**.
3. Nainstaluj Anime Benchmark a restartuj Home Assistant.
4. Settings -> Devices & services -> Add integration -> **Anime Benchmark**.
5. Přidej Lovelace resource typu JavaScript Module:
   `/api/anime_benchmark/static/anime-benchmark-card.js`

Dashboard karta:

```yaml
type: custom:anime-benchmark-card
title_entity: text.anime_benchmark_title
rating_entity: sensor.anime_benchmark_rating
height: 390
```

## Co rating znamená

TRACKED při přesné identitě zobrazuje kanonické V2 skóre. NEW zobrazuje podmíněný odhad založený na dostupné taxonomii a předpokládaném Story Arc=2, s rozsahem pro Arc=0 až 4. Rozsah není statistický interval spolehlivosti. Bez dostatečné taxonomie nebo při nejednoznačné identitě se skóre nedopočítává. AniList community score, popularita ani watch time nejsou vstupy skóre.

## Model update

Před budoucím releasem obnov datovaný `custom_components/anime_benchmark/affinity_v2_snapshot.json` z kanonického PROD trackeru a zkontroluj schválené rank registry a počty/franšízy. Aktualizuj odpovídající fixture očekávání v `tools/validate_v2.py` podle ověřeného snapshotu; neoslabuj kontrolu bez evidence. Musí projít V2, katalogové a ostatní CI kontroly. `tools/export_model_bundle.sql` a `model_bundle.json` patří k historickému V1.4 modelu.

## Stav

Affinity V2 je vydán od 0.5.0 (29. 10. 2026), aktuální verze 0.5.2 (LIVE acceptance pending). Audit 2. 12. 2026 potvrdil 0.5.1 v HA mirroru, shodu runtime a V2 modelu s GitHubem a úspěšný Validate/Release workflow. Původní validační gate V1.4 (Issue #1) je překonán, nikoliv zpětně prohlášen za splněný. Audit nezahrnoval nový interaktivní LIVE test.


## Search UX od 0.2.0

- Přesný název: titul se rovnou vyhodnotí.
- Částečný/nejasný název: karta zobrazí až 15 AniList kandidátů, přednostně ty s textem kdekoli v anglickém/romaji názvu. U každého ukazuje kanonické V2 skóre, předběžný odhad (≈) nebo — při chybějících datech.
- Po kliknutí na **Vybrat** se spočítá rating zvoleného titulu.
- Status bar ukazuje aktuální fázi a dobu zpracování.
- Rozbalovací **Aktivita** ukazuje poslední kroky operace.
- Karta volá přímo `anime_benchmark.search`; nepoužívá závod mezi `text.set_value` a `button.press`.


Vyhledávání funguje i podle slova uprostřed názvu (např. `Slime` nebo `Dungeon`), pokud AniList titul vrátí. Nejde o úplný lokální index všech titulů: samotný AniList API search negarantuje vyhledání libovolného fragmentu uprostřed slova.

## Layout

Od 0.2.2 má karta pevnou výšku (výchozí `390 px`). Kandidáti a výsledek používají vnitřní vertikální scroll pouze při přetečení. Dlouhé názvy se zobrazují maximálně na dva řádky a celý název zůstává dostupný v tooltipu. Výšku lze změnit parametrem `height` v YAML.


## v0.3 catalog awareness

The integration ships a read-only local tracker catalog exported from the canonical Supabase tracker.

For each AniList candidate/result the card displays:

- **TRACKED** — unique exact anime/donghua identity or AniList ID exists.
- **NEW** — no local tracker match was found.

**REVIEW** — ambiguous identity (including prefix or exact cross-media collision); no score and no Later import. The score snapshot never supplies identity candidates.

The frontend resource URL remains:

`/api/anime_benchmark/static/anime-benchmark-card.js`

From v0.3 this file is a stable loader. It imports the actual card implementation with a cache-busting query string on each page load. After the one-time transition to v0.3, normal browser reloads should pick up future card changes without manual resource URL versioning.

The card itself displays its UI version in the **Aktivita** footer, making backend/frontend version mismatches visible.


## Automatic Lovelace resource versioning (v0.3.2+)

The integration now manages its own Lovelace card resource when Lovelace resources use storage mode. On startup it:

1. Finds existing Anime Benchmark resources.
2. Updates the primary resource to the direct implementation URL with the installed integration version as a cache-busting query parameter.
3. Removes stale duplicate Anime Benchmark resource entries.

Example:

`/api/anime_benchmark/static/anime-benchmark-card.impl.js?v=0.3.2`

This removes the need to manually edit the resource URL after normal HACS updates.


## Release marker

Releases are triggered only when `.release-version` is updated to match the manifest version. This marker is intentionally committed last so the generated GitHub tag always contains the complete version payload.


## One-click Later importer

From v0.4 the final **NEW** benchmark result can be submitted directly to the canonical tracker as **Later**.

Runtime flow:

`NEW result -> + Later -> GitHub transaction -> tracker PROD writer -> Supabase`

The Home Assistant integration never receives a database credential and never writes to Supabase directly. It creates one immutable transaction file in `freezejcavi/anime-series-tracker`. The existing tracker GitHub Actions writer validates the transaction, applies it atomically, runs the continuity gate, and records it in the transaction ledger.

### One-time GitHub setup

Create a fine-grained GitHub personal access token limited to:

- Repository: `freezejcavi/anime-series-tracker`
- Repository permission: **Contents: Read and write**

No database credential is stored in Home Assistant.

Then open:

`Settings -> Devices & services -> Anime Benchmark -> Configure`

and paste the token. Leave the defaults unless the tracker repository/profile changes:

- repository: `freezejcavi/anime-series-tracker`
- branch: `main`
- profile: `pr_4a017461bfff446d`

A blank token field on a later Configure visit keeps the already stored token.

### Safety behavior

- The card exposes **+ Later** only for a final result classified as **NEW** (not REVIEW); the backend repeats the same decision.
- The backend re-fetches the AniList record by ID before submission; metadata is not trusted from browser JS.
- The transaction carries AniList ID, verified metadata, mapped taxonomy and benchmark audit values.
- The tracker importer checks AniList ID first and is duplicate-safe.
- Ambiguous franchise matches fail instead of guessing.
- Existing watched/active state is never silently overwritten.
- The card says **Odesláno importeru** after the GitHub transaction is accepted. This means submitted to the automatic importer, not a claim that the database workflow has already completed.


## Live tracker status overlay (v0.4.1+)

The bundled `catalog_index.json` remains the fast offline baseline for TRACKED/NEW detection.

For titles that are not present in that snapshot, the backend additionally reads the existing Home Assistant entity:

`sensor.anime_tracker_home_feed`

and checks its live queue attributes:

- `active_items`
- `later_items`
- `waiting_dub_items`
- `waiting_release_items`

The backend subscribes to changes of the existing HA feed and re-evaluates the current results; the card renders the backend decision without independent title matching. No polling timer or additional network request. A newly imported title therefore changes from **NEW** to **TRACKED** on the next normal tracker-feed update.

If the tracker feed entity is unavailable, the backend falls back to the bundled identity and score snapshots.

## Affinity V2 Benchmark — released in v0.5.0+

**V2 replaces the displayed V1.4 score.** The local V1.4 bundle is retained for
historical compatibility but is **not used** by the V2 benchmark runtime.

- **TRACKED (exact identity):** V2 franchise score from the existing Home
  Assistant `sensor.anime_tracker_home_feed` where that franchise is present
  in Active/Later/Waiting. Otherwise the package uses
  `affinity_v2_snapshot.json`, a **dated** read-only export from Supabase PROD
  (2026-12-02; 256 franchises / 255 scored / one deferred). This value is the
  PROD V2 result *at snapshot time*, not an assertion that the snapshot updates
  itself. Refresh the snapshot before future Benchmark releases.
- **REVIEW (only prefix match or ambiguous identity):** no numeric score is returned, to avoid
  silently assigning a different franchise's rating.
- **NEW:** AniList genres plus a conservative curated subset of non-spoiler
  tags are mapped to the approved V2 23-genre / 56-subgenre rank registries.
  The preview uses V2's 10/40/50 weights but **Story Arc is unknown**.
  It displays a conditional central proxy (Arc=2) and a 0..4 Arc range;
  this is not the canonical V2 result or a verified probability interval.
  Missing required taxonomy -> unscored, never a fabricated zero.
- Pre-watch NEW scores have no personal user-rating adjustment.
- **+ Later** retains GitHub immutable transaction workflow. Its benchmark
  audit metadata explicitly says `affinity-v2-prewatch-proxy` and does not
  pretend that the provisional estimate is the canonical post-import score.
- The backend reads the live HA queue for the latest tracked score and
  exposes the source/uncertainty. No direct Supabase secrets or polling in HA.

Future functional releases should pass `python tools/validate_v2.py`, `python tools/validate_identity.py`, `node tools/validate_identity_frontend.cjs`, the existing catalog/bundle/slot checks, Python compilation, JavaScript syntax check and a live HA smoke test of tracked / new / no-tags / + Later as applicable. Documentation-only updates do not require a HACS release or deployment.

## 0.5.2 identity fix (#7)

Read-only PROD exports: 109 anime/donghua identities (including known AniList IDs), 147 excluded franchises used only for exact-collision protection, 256 score rows. All 253 previous score values and rank registries are unchanged; ranks can shift as new titles enter the catalog. Known excluded identities cannot become TRACKED via the score snapshot or live feed. Live rows expose medium, not animation origin: a previously unknown franchise can only enter through an exact animated franchise-title match, never a generic content title or prefix. Ambiguous identities remain non-importable. The canonical writer's existing ID and exact-name duplicate checks remain unchanged. No PROD DML, model formula change, polling or new credential. Offline tests mock the writer and do not import a real title. Owner HACS smoke remains pending.
