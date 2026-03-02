#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="/workspaces/ubuntu"
VENV_PATH="$PROJECT_ROOT/.venv"

RIFTDECKS_URL="${1:-https://riftdecks.com/riftbound-tournaments/riftbound-regional-qualifier-las-vegas-final-standings-tournament-decks-5163}"
LOCATOR_URL="${2:-https://locator.riftbound.uvsgames.com/events/365709}"
MIN_GAMES="${MIN_GAMES:-3}"
CHAMPION_FILTER="${CHAMPION_FILTER:-Draven}"
SEARCH_LIMIT="${SEARCH_LIMIT:-20}"
INSTALL_DEPS="${INSTALL_DEPS:-1}"

cd "$PROJECT_ROOT"

if [ ! -d "$VENV_PATH" ]; then
  python3 -m venv "$VENV_PATH"
fi

# shellcheck disable=SC1091
source "$VENV_PATH/bin/activate"

if [ "$INSTALL_DEPS" = "1" ]; then
  python -m pip install --upgrade pip
  python -m pip install -e ".[dev]"
fi

export PYTHONPATH=src

python -m riftbound_analytics.cli init-db

ingest_output="$(python -m riftbound_analytics.cli ingest-riftdecks "$RIFTDECKS_URL")"
echo "$ingest_output"

tournament_id="$(echo "$ingest_output" | sed -n 's/.*tournament_id=\([0-9]\+\).*/\1/p' | tail -n 1)"
if [ -z "$tournament_id" ]; then
  echo "ERROR: Could not parse tournament_id from RiftDecks ingest output." >&2
  exit 1
fi

python -m riftbound_analytics.cli ingest-locator "$LOCATOR_URL" --link-tournament-id "$tournament_id"
python -m riftbound_analytics.cli map-legends --tournament-id "$tournament_id"
python -m riftbound_analytics.cli report-matchups --tournament-id "$tournament_id" --min-games "$MIN_GAMES"
python -m riftbound_analytics.cli search-decks --tournament-id "$tournament_id" --champion "$CHAMPION_FILTER" --limit "$SEARCH_LIMIT"

echo
echo "Pipeline complete for tournament_id=$tournament_id"
echo "Run dashboard with: streamlit run src/riftbound_analytics/dashboard.py"
