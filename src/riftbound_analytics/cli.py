from __future__ import annotations

from typing import Optional

import typer
from sqlalchemy import select

from .analytics import compute_matchup_stats
from .config import get_settings
from .db import init_db, session_scope
from .models import Deck, Match, Tournament
from .scrapers import LocatorScraper, RiftDecksScraper
from .service import deck_search_query, map_legends_to_matches, upsert_locator_event, upsert_riftdecks_tournament

app = typer.Typer(help="Riftbound scraping + analytics CLI", no_args_is_help=True)


@app.command("init-db")
def init_db_command() -> None:
    init_db()
    typer.echo("Database initialized.")


@app.command("list-tournaments")
def list_tournaments() -> None:
    with session_scope() as session:
        rows = session.execute(select(Tournament).order_by(Tournament.id.asc())).scalars().all()

    if not rows:
        typer.echo("No tournaments found.")
        return

    for row in rows:
        typer.echo(
            f"id={row.id} | name={row.name} | date={row.event_date} | format={row.format_name} | size={row.tournament_size}"
        )


@app.command("ingest-riftdecks")
def ingest_riftdecks(
    url: str = typer.Argument(..., help="RiftDecks tournament URL"),
    enrich_decks: bool = typer.Option(False, help="Fetch each deck page for extra metadata"),
) -> None:
    settings = get_settings()
    scraper = RiftDecksScraper(
        timeout_seconds=settings.http_timeout_seconds,
        use_mirror=settings.riftdecks_use_mirror,
    )

    payload = scraper.scrape_tournament(url)
    if enrich_decks:
        payload.decks = scraper.enrich_decks_from_pages(payload.decks)

    with session_scope() as session:
        tournament = upsert_riftdecks_tournament(session, payload)
        session.flush()
        tournament_id = tournament.id

    typer.echo(
        f"Ingested RiftDecks event into tournament_id={tournament_id} with {len(payload.decks)} decks."
    )


@app.command("ingest-locator")
def ingest_locator(
    url: str = typer.Argument(..., help="Locator event URL (e.g. https://locator.riftbound.uvsgames.com/events/365709)"),
    link_tournament_id: Optional[int] = typer.Option(None, help="Attach locator rounds/matches to existing tournament_id"),
) -> None:
    settings = get_settings()
    scraper = LocatorScraper(timeout_seconds=settings.http_timeout_seconds)
    payload = scraper.scrape_event(url)

    with session_scope() as session:
        tournament = upsert_locator_event(session, payload, link_tournament_id=link_tournament_id)
        session.flush()
        tournament_id = tournament.id

    typer.echo(
        f"Ingested locator event into tournament_id={tournament_id} with {len(payload.rounds)} rounds and {len(payload.matches)} matches."
    )


@app.command("map-legends")
def map_legends(
    tournament_id: Optional[int] = typer.Option(None, help="Only map matches for this tournament_id"),
) -> None:
    with session_scope() as session:
        target_ids: list[int]
        if tournament_id:
            target_ids = [tournament_id]
        else:
            target_ids = [row.id for row in session.execute(select(Tournament.id)).all()]

        total_updated = 0
        for target_id in target_ids:
            total_updated += map_legends_to_matches(session, target_id)

    typer.echo(f"Updated legend/champion fields on {total_updated} matches.")


@app.command("search-decks")
def search_decks(
    champion: Optional[str] = typer.Option(None, help="Champion name contains filter"),
    tournament_id: Optional[int] = typer.Option(None, help="Filter by tournament_id"),
    limit: int = typer.Option(30, min=1, max=500),
) -> None:
    with session_scope() as session:
        stmt = deck_search_query(session, tournament_id=tournament_id, champion=champion).limit(limit)
        rows = session.execute(stmt).scalars().all()

    if not rows:
        typer.echo("No matching decks found.")
        return

    for deck in rows:
        typer.echo(
            " | ".join(
                [
                    f"tournament_id={deck.tournament_id}",
                    f"place={deck.placement_label or '-'}",
                    f"legend={deck.legend_name or '-'}",
                    f"champion={deck.champion_name or '-'}",
                    f"player={deck.player_name or '-'}",
                    f"size={deck.event_size or '-'}",
                ]
            )
        )


@app.command("report-matchups")
def report_matchups(
    tournament_id: Optional[int] = typer.Option(None, help="Filter by tournament_id"),
    min_games: int = typer.Option(3, min=1, help="Minimum games per directed matchup"),
    limit: int = typer.Option(40, min=1, max=500),
) -> None:
    with session_scope() as session:
        rows = compute_matchup_stats(session, tournament_id=tournament_id, min_games=min_games)

    if not rows:
        typer.echo("No matchup stats available. Run `riftbound map-legends` after both ingestions.")
        return

    typer.echo("winner -> loser | wins/games | win_rate")
    for row in rows[:limit]:
        typer.echo(
            f"{row.winner_champion} -> {row.loser_champion} | {row.wins}/{row.games} | {row.win_rate:.1%}"
        )


@app.command("train-xgboost")
def train_xgboost(
    tournament_id: Optional[int] = typer.Option(None, help="Filter by tournament_id"),
) -> None:
    try:
        from .ml import train_matchup_xgboost
    except Exception as exc:  # pragma: no cover - environment/runtime dependent
        typer.echo(
            "XGBoost runtime is unavailable. Ensure OpenMP runtime is present "
            "(e.g. apt package `libgomp1`) and reinstall `xgboost` in the active venv.",
            err=True,
        )
        typer.echo(f"Original error: {exc}", err=True)
        raise typer.Exit(code=1)

    with session_scope() as session:
        result = train_matchup_xgboost(session, tournament_id=tournament_id)

    typer.echo(
        f"Model trained | samples={result.samples} | features={result.features} | "
        f"accuracy={result.accuracy:.3f} | roc_auc={result.roc_auc:.3f}"
    )
    typer.echo("Top features:")
    for feature, score in result.top_features:
        typer.echo(f"  {feature}: {score:.5f}")


@app.command("counts")
def counts() -> None:
    with session_scope() as session:
        tournament_count = session.execute(select(Tournament)).scalars().all()
        deck_count = session.execute(select(Deck)).scalars().all()
        match_count = session.execute(select(Match)).scalars().all()

    typer.echo(f"tournaments={len(tournament_count)} decks={len(deck_count)} matches={len(match_count)}")


if __name__ == "__main__":
    app()
