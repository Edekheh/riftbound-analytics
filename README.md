# Riftbound Scraping + Analytics Project

This project ingests:

- `riftdecks.com` tournament/deck data (legend/champion, placement, tournament size, player)
- `locator.riftbound.uvsgames.com` event rounds + full match bracket data

It stores everything in SQLite and exposes:

- searchable deck table (`legend champion + place + tournament size`)
- legend-vs-legend win-rate analytics
- optional XGBoost matchup model training
- Streamlit dashboard for browsing and reporting

## Stack

- Python 3.11+
- SQLAlchemy + SQLite
- Typer CLI
- Pandas
- XGBoost
- Streamlit

## Project Layout

- `src/riftbound_analytics/scrapers/riftdecks.py` - RiftDecks ingestion (uses `r.jina.ai` mirror by default)
- `src/riftbound_analytics/scrapers/locator.py` - Locator ingestion via public API
- `src/riftbound_analytics/models.py` - DB schema
- `src/riftbound_analytics/service.py` - upsert + legend mapping logic
- `src/riftbound_analytics/analytics.py` - matchup statistics
- `src/riftbound_analytics/ml.py` - XGBoost training
- `src/riftbound_analytics/dashboard.py` - Streamlit UI
- `src/riftbound_analytics/cli.py` - `riftbound` CLI

## Setup

```bash
cd /workspaces/ubuntu
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
```

## Environment

Create `.env` from `.env.example` if needed.

Default DB path is `sqlite:///data/riftbound.db`.

## Quick Start With Your URLs

```bash
source .venv/bin/activate
riftbound init-db

# 1) Ingest riftdecks tournament + decks
riftbound ingest-riftdecks \
  "https://riftdecks.com/riftbound-tournaments/riftbound-regional-qualifier-las-vegas-final-standings-tournament-decks-5163"

# Optional: enrich each deck by opening deck pages
# riftbound ingest-riftdecks "..." --enrich-decks

# 2) Ingest locator event bracket (all rounds)
# Link it to the same tournament_id printed above (example uses 1)
riftbound ingest-locator \
  "https://locator.riftbound.uvsgames.com/events/365709" \
  --link-tournament-id 1

# 3) Map player names to legends/champions inside matches
riftbound map-legends --tournament-id 1

# 4) Report legend-vs-legend win rates
riftbound report-matchups --tournament-id 1 --min-games 5

# 5) Search deck DB (legend/champion + place + tournament size)
riftbound search-decks --tournament-id 1 --champion Draven --limit 50
```

## Fully Automated Run

Run the entire setup + ingest + mapping + reports pipeline with one command:

```bash
bash scripts/run_pipeline.sh
```

Optional arguments:

```bash
bash scripts/run_pipeline.sh "<riftdecks_tournament_url>" "<locator_event_url>"
```

Optional environment overrides:

```bash
INSTALL_DEPS=0 MIN_GAMES=5 CHAMPION_FILTER=Irelia SEARCH_LIMIT=40 bash scripts/run_pipeline.sh
```

## Run Dashboard

```bash
source .venv/bin/activate
streamlit run src/riftbound_analytics/dashboard.py
```

The dashboard includes:

- tournament picker
- deck search table
- legend summary win rates
- directed matchup table
- win-rate matrix

## Train XGBoost Model

```bash
source .venv/bin/activate
riftbound train-xgboost --tournament-id 1
```

## Useful Commands

```bash
riftbound list-tournaments
riftbound counts
```

## Notes

- Direct `riftdecks.com` requests are often Cloudflare-protected. This project defaults to `r.jina.ai/http://...` mirror for reliable parsing.
- Locator round data is pulled from public API endpoints:
  - `/api/v2/events/{event_id}/`
  - `/api/v2/tournament-rounds/{round_id}/matches/`
- Legend matchup analytics require both:
  1. deck ingest (`riftdecks`) and
  2. match ingest (`locator`),
  followed by `riftbound map-legends`.
- If `train-xgboost` fails with an OpenMP error, ensure the container has `libgomp1` and reinstall `xgboost` in your venv.
