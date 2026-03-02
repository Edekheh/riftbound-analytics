from __future__ import annotations

import pandas as pd
import streamlit as st
from sqlalchemy import select

try:
    from .analytics import legend_summary, matchup_dataframe, winrate_matrix
    from .db import session_scope
    from .models import Deck, Tournament
except ImportError:
    # Supports running as a direct script via `streamlit run ...`
    from riftbound_analytics.analytics import legend_summary, matchup_dataframe, winrate_matrix
    from riftbound_analytics.db import session_scope
    from riftbound_analytics.models import Deck, Tournament


st.set_page_config(page_title="Riftbound Matchup Analytics", layout="wide")


@st.cache_data(show_spinner=False)
def _load_tournaments() -> pd.DataFrame:
    with session_scope() as session:
        rows = session.execute(select(Tournament).order_by(Tournament.event_date.desc().nullslast())).scalars().all()

    return pd.DataFrame(
        [
            {
                "id": row.id,
                "name": row.name,
                "date": row.event_date,
                "format": row.format_name,
                "size": row.tournament_size,
            }
            for row in rows
        ]
    )


@st.cache_data(show_spinner=False)
def _load_decks(tournament_id: int | None = None) -> pd.DataFrame:
    with session_scope() as session:
        stmt = select(Deck)
        if tournament_id:
            stmt = stmt.where(Deck.tournament_id == tournament_id)
        rows = session.execute(stmt.order_by(Deck.placement_rank.asc().nullslast())).scalars().all()

    return pd.DataFrame(
        [
            {
                "tournament_id": row.tournament_id,
                "placement": row.placement_label,
                "legend": row.legend_name,
                "champion": row.champion_name,
                "player": row.player_name,
                "wins": row.wins,
                "losses": row.losses,
                "draws": row.draws,
                "event_size": row.event_size,
                "deck_url": row.deck_url,
            }
            for row in rows
        ]
    )


def main() -> None:
    st.title("Riftbound Tournament Analytics")
    st.caption("Search decklists, inspect legend-vs-legend win rates, and view matchup signals.")

    tournaments_df = _load_tournaments()
    if tournaments_df.empty:
        st.warning("No tournaments in DB yet. Run CLI ingestion first.")
        return

    tournament_options = {"All": None}
    for _, row in tournaments_df.iterrows():
        label = f"{int(row['id'])}: {row['name']} ({row['date']})"
        tournament_options[label] = int(row["id"])

    col1, col2, col3 = st.columns([2, 1, 1])
    selected_label = col1.selectbox("Tournament", options=list(tournament_options.keys()), index=0)
    tournament_id = tournament_options[selected_label]
    min_games = col2.number_input("Min games per matchup", min_value=1, max_value=200, value=5, step=1)
    champion_filter = col3.text_input("Champion filter", value="")

    decks_df = _load_decks(tournament_id)
    if champion_filter.strip():
        decks_df = decks_df[
            decks_df["champion"].fillna("").str.contains(champion_filter, case=False, regex=False)
            | decks_df["legend"].fillna("").str.contains(champion_filter, case=False, regex=False)
        ]

    st.subheader("Deck Search")
    st.dataframe(decks_df, use_container_width=True, hide_index=True)

    with session_scope() as session:
        matchup_df = matchup_dataframe(session, tournament_id=tournament_id, min_games=min_games)
        summary_df = legend_summary(session, tournament_id=tournament_id)
        matrix_df = winrate_matrix(session, tournament_id=tournament_id, min_games=min_games)

    st.subheader("Legend Summary")
    st.dataframe(summary_df, use_container_width=True, hide_index=True)

    st.subheader("Directed Matchups")
    st.dataframe(
        matchup_df.sort_values(["games", "win_rate"], ascending=[False, False]),
        use_container_width=True,
        hide_index=True,
    )

    st.subheader("Win-Rate Matrix")
    if matrix_df.empty:
        st.info("No matrix data yet. Ensure matches are ingested and legends are mapped.")
    else:
        st.dataframe((matrix_df * 100).round(1), use_container_width=True)


if __name__ == "__main__":
    main()
