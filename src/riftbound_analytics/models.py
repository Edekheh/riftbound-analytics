from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class Tournament(Base):
    __tablename__ = "tournaments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    event_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    format_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    tournament_size: Mapped[int | None] = mapped_column(Integer, nullable=True)
    location: Mapped[str | None] = mapped_column(String(128), nullable=True)
    metadata_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    sources: Mapped[list["TournamentSource"]] = relationship(back_populates="tournament", cascade="all, delete-orphan")
    decks: Mapped[list["Deck"]] = relationship(back_populates="tournament", cascade="all, delete-orphan")
    matches: Mapped[list["Match"]] = relationship(back_populates="tournament", cascade="all, delete-orphan")


class TournamentSource(Base):
    __tablename__ = "tournament_sources"
    __table_args__ = (
        UniqueConstraint("source", "source_event_id", name="uq_tournament_source_event"),
        UniqueConstraint("tournament_id", "source", name="uq_tournament_source_per_tournament"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tournament_id: Mapped[int] = mapped_column(ForeignKey("tournaments.id", ondelete="CASCADE"), nullable=False)
    source: Mapped[str] = mapped_column(String(32), nullable=False)
    source_event_id: Mapped[str] = mapped_column(String(64), nullable=False)
    source_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    metadata_json: Mapped[str | None] = mapped_column(Text, nullable=True)

    tournament: Mapped[Tournament] = relationship(back_populates="sources")


class Deck(Base):
    __tablename__ = "decks"
    __table_args__ = (
        UniqueConstraint("tournament_id", "deck_url", name="uq_deck_tournament_url"),
        Index("ix_decks_champion", "champion_name"),
        Index("ix_decks_legend", "legend_name"),
        Index("ix_decks_player_key", "player_key"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tournament_id: Mapped[int] = mapped_column(ForeignKey("tournaments.id", ondelete="CASCADE"), nullable=False)
    source_deck_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    deck_url: Mapped[str] = mapped_column(String(512), nullable=False)
    deck_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    player_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    player_key: Mapped[str | None] = mapped_column(String(255), nullable=True)
    legend_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    champion_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    placement_label: Mapped[str | None] = mapped_column(String(64), nullable=True)
    placement_rank: Mapped[int | None] = mapped_column(Integer, nullable=True)
    wins: Mapped[int | None] = mapped_column(Integer, nullable=True)
    losses: Mapped[int | None] = mapped_column(Integer, nullable=True)
    draws: Mapped[int | None] = mapped_column(Integer, nullable=True)
    event_size: Mapped[int | None] = mapped_column(Integer, nullable=True)
    metadata_json: Mapped[str | None] = mapped_column(Text, nullable=True)

    tournament: Mapped[Tournament] = relationship(back_populates="decks")


class Match(Base):
    __tablename__ = "matches"
    __table_args__ = (
        UniqueConstraint("source", "source_match_id", name="uq_match_source_id"),
        Index("ix_matches_round", "source_round_id"),
        Index("ix_matches_legends", "champion1", "champion2"),
        Index("ix_matches_player_keys", "player1_key", "player2_key"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tournament_id: Mapped[int] = mapped_column(ForeignKey("tournaments.id", ondelete="CASCADE"), nullable=False)
    source: Mapped[str] = mapped_column(String(32), nullable=False)
    source_match_id: Mapped[str] = mapped_column(String(64), nullable=False)
    source_round_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    round_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    table_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    player1_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    player2_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    player1_key: Mapped[str | None] = mapped_column(String(255), nullable=True)
    player2_key: Mapped[str | None] = mapped_column(String(255), nullable=True)
    winner_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    winner_key: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_draw: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_bye: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    games_won_by_winner: Mapped[int | None] = mapped_column(Integer, nullable=True)
    games_won_by_loser: Mapped[int | None] = mapped_column(Integer, nullable=True)
    games_drawn: Mapped[int | None] = mapped_column(Integer, nullable=True)
    legend1: Mapped[str | None] = mapped_column(String(255), nullable=True)
    legend2: Mapped[str | None] = mapped_column(String(255), nullable=True)
    champion1: Mapped[str | None] = mapped_column(String(128), nullable=True)
    champion2: Mapped[str | None] = mapped_column(String(128), nullable=True)
    winning_champion: Mapped[str | None] = mapped_column(String(128), nullable=True)
    metadata_json: Mapped[str | None] = mapped_column(Text, nullable=True)

    tournament: Mapped[Tournament] = relationship(back_populates="matches")
