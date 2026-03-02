from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Match


@dataclass
class MatchupStat:
    winner_champion: str
    loser_champion: str
    wins: int
    games: int
    win_rate: float


def _iter_scored_matches(session: Session, tournament_id: int | None = None):
    stmt = select(Match).where(
        Match.champion1.is_not(None),
        Match.champion2.is_not(None),
        Match.winning_champion.is_not(None),
        Match.is_draw.is_(False),
        Match.is_bye.is_(False),
    )
    if tournament_id:
        stmt = stmt.where(Match.tournament_id == tournament_id)

    return session.execute(stmt).scalars().all()


def compute_matchup_stats(session: Session, tournament_id: int | None = None, min_games: int = 1) -> list[MatchupStat]:
    wins_by_pair: dict[tuple[str, str], int] = defaultdict(int)
    games_by_pair: dict[tuple[str, str], int] = defaultdict(int)

    for match in _iter_scored_matches(session, tournament_id=tournament_id):
        c1 = (match.champion1 or "").strip()
        c2 = (match.champion2 or "").strip()
        winner = (match.winning_champion or "").strip()

        if not c1 or not c2 or c1 == c2:
            continue

        games_by_pair[(c1, c2)] += 1
        games_by_pair[(c2, c1)] += 1

        if winner == c1:
            wins_by_pair[(c1, c2)] += 1
        elif winner == c2:
            wins_by_pair[(c2, c1)] += 1

    rows: list[MatchupStat] = []
    for pair, games in games_by_pair.items():
        if games < min_games:
            continue
        wins = wins_by_pair.get(pair, 0)
        rows.append(
            MatchupStat(
                winner_champion=pair[0],
                loser_champion=pair[1],
                wins=wins,
                games=games,
                win_rate=(wins / games) if games else 0.0,
            )
        )

    rows.sort(key=lambda row: (row.games, row.win_rate), reverse=True)
    return rows


def matchup_dataframe(session: Session, tournament_id: int | None = None, min_games: int = 1) -> pd.DataFrame:
    rows = compute_matchup_stats(session, tournament_id=tournament_id, min_games=min_games)
    if not rows:
        return pd.DataFrame(columns=["winner_champion", "loser_champion", "wins", "games", "win_rate"])

    data = [
        {
            "winner_champion": row.winner_champion,
            "loser_champion": row.loser_champion,
            "wins": row.wins,
            "games": row.games,
            "win_rate": row.win_rate,
        }
        for row in rows
    ]
    return pd.DataFrame(data)


def winrate_matrix(session: Session, tournament_id: int | None = None, min_games: int = 1) -> pd.DataFrame:
    df = matchup_dataframe(session, tournament_id=tournament_id, min_games=min_games)
    if df.empty:
        return pd.DataFrame()

    matrix = df.pivot(index="winner_champion", columns="loser_champion", values="win_rate")
    return matrix.sort_index(axis=0).sort_index(axis=1)


def legend_summary(session: Session, tournament_id: int | None = None) -> pd.DataFrame:
    matches = _iter_scored_matches(session, tournament_id=tournament_id)

    totals: dict[str, dict[str, int]] = defaultdict(lambda: {"wins": 0, "games": 0})
    for match in matches:
        c1 = (match.champion1 or "").strip()
        c2 = (match.champion2 or "").strip()
        winner = (match.winning_champion or "").strip()

        if not c1 or not c2:
            continue

        totals[c1]["games"] += 1
        totals[c2]["games"] += 1

        if winner in totals:
            totals[winner]["wins"] += 1

    rows = []
    for champion, metrics in totals.items():
        games = metrics["games"]
        wins = metrics["wins"]
        rows.append({"champion": champion, "wins": wins, "games": games, "win_rate": wins / games if games else 0.0})

    if not rows:
        return pd.DataFrame(columns=["champion", "wins", "games", "win_rate"])

    return pd.DataFrame(rows).sort_values(["games", "win_rate"], ascending=[False, False]).reset_index(drop=True)
