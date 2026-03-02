from __future__ import annotations

import json
import re
from typing import Optional

from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from .models import Deck, Match, Tournament, TournamentSource
from .scrapers import LocatorEventPayload, RiftTournamentPayload
from .utils import normalize_player_name


def _normalize_event_name(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower())


def _ensure_tournament_source(
    session: Session,
    *,
    tournament: Tournament,
    source: str,
    source_event_id: str,
    source_url: str | None,
    metadata: dict | None = None,
) -> TournamentSource:
    existing = session.execute(
        select(TournamentSource).where(
            TournamentSource.source == source,
            TournamentSource.source_event_id == source_event_id,
        )
    ).scalar_one_or_none()

    if existing:
        existing.tournament = tournament
        existing.source_url = source_url
        existing.metadata_json = json.dumps(metadata or {}, ensure_ascii=False)
        return existing

    source_row = TournamentSource(
        tournament=tournament,
        source=source,
        source_event_id=source_event_id,
        source_url=source_url,
        metadata_json=json.dumps(metadata or {}, ensure_ascii=False),
    )
    session.add(source_row)
    return source_row


def _find_tournament_by_source(session: Session, *, source: str, source_event_id: str) -> Tournament | None:
    source_row = session.execute(
        select(TournamentSource).where(
            TournamentSource.source == source,
            TournamentSource.source_event_id == source_event_id,
        )
    ).scalar_one_or_none()
    if source_row:
        return source_row.tournament
    return None


def _find_best_tournament_match(session: Session, name: str, event_date: str | None) -> Tournament | None:
    norm_target = _normalize_event_name(name)
    tournaments = session.execute(select(Tournament)).scalars().all()
    for tournament in tournaments:
        if event_date and tournament.event_date and str(tournament.event_date) != event_date:
            continue
        if _normalize_event_name(tournament.name) == norm_target:
            return tournament
    return None


def upsert_riftdecks_tournament(session: Session, payload: RiftTournamentPayload) -> Tournament:
    tournament = None
    if payload.source_event_id:
        tournament = _find_tournament_by_source(
            session,
            source="riftdecks",
            source_event_id=payload.source_event_id,
        )

    if not tournament:
        tournament = _find_best_tournament_match(session, payload.name, payload.event_date)

    if not tournament:
        tournament = Tournament(name=payload.name)
        session.add(tournament)

    tournament.name = payload.name
    if payload.event_date:
        from .utils import parse_date

        parsed_date = parse_date(payload.event_date)
        if parsed_date:
            tournament.event_date = parsed_date
    tournament.format_name = payload.format_name or tournament.format_name
    tournament.tournament_size = payload.tournament_size or tournament.tournament_size
    tournament.location = payload.location or tournament.location

    source_event_id = payload.source_event_id or payload.source_url
    _ensure_tournament_source(
        session,
        tournament=tournament,
        source="riftdecks",
        source_event_id=str(source_event_id),
        source_url=payload.source_url,
        metadata={"deck_count": len(payload.decks)},
    )

    existing_decks = {
        deck.deck_url: deck
        for deck in session.execute(select(Deck).where(Deck.tournament_id == tournament.id)).scalars().all()
        if tournament.id
    }

    for entry in payload.decks:
        deck = existing_decks.get(entry.deck_url)
        if not deck:
            deck = Deck(tournament=tournament, deck_url=entry.deck_url)
            session.add(deck)

        deck.source_deck_id = entry.deck_id
        deck.deck_name = entry.deck_name
        deck.player_name = entry.player_name
        deck.player_key = normalize_player_name(entry.player_name)
        deck.legend_name = entry.legend_name
        deck.champion_name = entry.champion_name
        deck.placement_label = entry.placement_label
        deck.placement_rank = entry.placement_rank
        deck.wins = entry.wins
        deck.losses = entry.losses
        deck.draws = entry.draws
        deck.event_size = entry.event_size

    return tournament


def upsert_locator_event(
    session: Session,
    payload: LocatorEventPayload,
    link_tournament_id: Optional[int] = None,
) -> Tournament:
    tournament = _find_tournament_by_source(
        session,
        source="locator",
        source_event_id=payload.source_event_id,
    )

    if not tournament and link_tournament_id:
        tournament = session.get(Tournament, link_tournament_id)

    if not tournament:
        tournament = _find_best_tournament_match(session, payload.name, payload.event_date)

    if not tournament:
        tournament = Tournament(name=payload.name)
        session.add(tournament)

    from .utils import parse_date

    tournament.name = tournament.name or payload.name
    if payload.event_date and not tournament.event_date:
        tournament.event_date = parse_date(payload.event_date)
    tournament.format_name = tournament.format_name or payload.format_name
    tournament.tournament_size = tournament.tournament_size or payload.tournament_size

    _ensure_tournament_source(
        session,
        tournament=tournament,
        source="locator",
        source_event_id=payload.source_event_id,
        source_url=payload.source_url,
        metadata={"round_count": len(payload.rounds)},
    )

    existing_matches = {
        m.source_match_id: m
        for m in session.execute(
            select(Match).where(Match.tournament_id == tournament.id, Match.source == "locator")
        ).scalars().all()
        if tournament.id
    }

    for entry in payload.matches:
        match = existing_matches.get(entry.source_match_id)
        if not match:
            match = Match(
                tournament=tournament,
                source="locator",
                source_match_id=entry.source_match_id,
            )
            session.add(match)

        match.source_round_id = entry.source_round_id
        match.round_number = entry.round_number
        match.table_number = entry.table_number
        match.player1_name = entry.player1_name
        match.player2_name = entry.player2_name
        match.player1_key = normalize_player_name(entry.player1_name or "")
        match.player2_key = normalize_player_name(entry.player2_name or "")
        match.winner_name = entry.winner_name
        match.winner_key = normalize_player_name(entry.winner_name or "")
        match.is_draw = bool(entry.is_draw)
        match.is_bye = bool(entry.is_bye)
        match.games_won_by_winner = entry.games_won_by_winner
        match.games_won_by_loser = entry.games_won_by_loser
        match.games_drawn = entry.games_drawn
        match.metadata_json = json.dumps(entry.metadata, ensure_ascii=False)

    return tournament


def map_legends_to_matches(session: Session, tournament_id: int) -> int:
    deck_rows = session.execute(select(Deck).where(Deck.tournament_id == tournament_id)).scalars().all()
    player_to_deck: dict[str, Deck] = {}

    for deck in deck_rows:
        if not deck.player_key:
            continue
        existing = player_to_deck.get(deck.player_key)
        if not existing:
            player_to_deck[deck.player_key] = deck
            continue

        existing_rank = existing.placement_rank or 999999
        current_rank = deck.placement_rank or 999999
        if current_rank < existing_rank:
            player_to_deck[deck.player_key] = deck

    updated = 0
    match_rows = session.execute(select(Match).where(Match.tournament_id == tournament_id)).scalars().all()
    for match in match_rows:
        d1 = player_to_deck.get(match.player1_key or "")
        d2 = player_to_deck.get(match.player2_key or "")

        before = (match.champion1, match.champion2, match.winning_champion, match.legend1, match.legend2)

        if d1:
            match.champion1 = d1.champion_name
            match.legend1 = d1.legend_name
        if d2:
            match.champion2 = d2.champion_name
            match.legend2 = d2.legend_name

        winning = None
        if match.winner_key and d1 and match.winner_key == match.player1_key:
            winning = d1.champion_name
        elif match.winner_key and d2 and match.winner_key == match.player2_key:
            winning = d2.champion_name
        match.winning_champion = winning

        after = (match.champion1, match.champion2, match.winning_champion, match.legend1, match.legend2)
        if before != after:
            updated += 1

    return updated


def deck_search_query(session: Session, tournament_id: int | None = None, champion: str | None = None) -> Select[tuple[Deck]]:
    stmt: Select[tuple[Deck]] = select(Deck)
    if tournament_id:
        stmt = stmt.where(Deck.tournament_id == tournament_id)
    if champion:
        stmt = stmt.where(Deck.champion_name.ilike(f"%{champion}%"))
    return stmt.order_by(Deck.placement_rank.asc().nullslast(), Deck.player_name.asc())
