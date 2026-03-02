from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Optional

import requests

from ..utils import parse_date, parse_int


EVENT_ID_RE = re.compile(r"/events/(\d+)")


@dataclass
class LocatorMatchEntry:
    source_match_id: str
    source_round_id: str
    round_number: Optional[int]
    table_number: Optional[int]
    player1_name: Optional[str]
    player2_name: Optional[str]
    winner_name: Optional[str]
    is_draw: bool
    is_bye: bool
    games_won_by_winner: Optional[int]
    games_won_by_loser: Optional[int]
    games_drawn: Optional[int]
    metadata: dict[str, Any]


@dataclass
class LocatorEventPayload:
    source_event_id: str
    source_url: str
    name: str
    event_date: Optional[str]
    format_name: Optional[str]
    tournament_size: Optional[int]
    rounds: list[dict[str, Any]]
    matches: list[LocatorMatchEntry]


class LocatorScraper:
    def __init__(self, timeout_seconds: int = 30, api_base_url: str = "https://api.cloudflare.riftbound.uvsgames.com/hydraproxy"):
        self.timeout_seconds = timeout_seconds
        self.api_base_url = api_base_url.rstrip("/")
        self.session = requests.Session()
        self.session.headers.update(
            {
                "User-Agent": (
                    "Mozilla/5.0 (X11; Linux x86_64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/123.0.0.0 Safari/537.36"
                )
            }
        )

    @staticmethod
    def extract_event_id(source_url: str) -> str:
        match = EVENT_ID_RE.search(source_url)
        if not match:
            raise ValueError(f"Could not extract event ID from URL: {source_url}")
        return match.group(1)

    def _get_json(self, path: str) -> dict[str, Any]:
        response = self.session.get(f"{self.api_base_url}{path}", timeout=self.timeout_seconds)
        response.raise_for_status()
        return response.json()

    def fetch_event_details(self, event_id: str) -> dict[str, Any]:
        return self._get_json(f"/api/v2/events/{event_id}/")

    def fetch_round_matches(self, round_id: int | str) -> dict[str, Any]:
        return self._get_json(f"/api/v2/tournament-rounds/{round_id}/matches/")

    @staticmethod
    def _relationship_name(rel: dict[str, Any]) -> Optional[str]:
        user_event_status = rel.get("user_event_status") or {}
        if user_event_status.get("best_identifier"):
            return user_event_status.get("best_identifier")
        player = rel.get("player") or {}
        return player.get("best_identifier")

    @staticmethod
    def _extract_player_names(match_payload: dict[str, Any]) -> tuple[Optional[str], Optional[str]]:
        rels = match_payload.get("player_match_relationships") or []
        if not rels:
            return None, None

        def rel_sort_key(rel: dict[str, Any]) -> tuple[int, int]:
            order = rel.get("player_order")
            if order is None:
                return (99, rel.get("id") or 0)
            return (order, rel.get("id") or 0)

        ordered = sorted(rels, key=rel_sort_key)
        players = [LocatorScraper._relationship_name(rel) for rel in ordered]

        player1 = players[0] if len(players) > 0 else None
        player2 = players[1] if len(players) > 1 else None
        return player1, player2

    @staticmethod
    def _winner_name(match_payload: dict[str, Any], p1: Optional[str], p2: Optional[str]) -> Optional[str]:
        winner_id = match_payload.get("winning_player")
        if not winner_id:
            return None

        for rel in match_payload.get("player_match_relationships") or []:
            player = rel.get("player") or {}
            if player.get("id") == winner_id:
                return LocatorScraper._relationship_name(rel)

        # Fallback when winner ID exists but relationship payload is incomplete.
        if p1 and not p2:
            return p1
        if p2 and not p1:
            return p2
        return None

    def scrape_event(self, source_url: str) -> LocatorEventPayload:
        event_id = self.extract_event_id(source_url)
        event = self.fetch_event_details(event_id)

        rounds: list[dict[str, Any]] = []
        for phase in event.get("tournament_phases") or []:
            for rnd in phase.get("rounds") or []:
                rounds.append(
                    {
                        "id": rnd.get("id"),
                        "round_number": rnd.get("round_number"),
                        "phase_name": phase.get("phase_name"),
                        "status": rnd.get("status"),
                    }
                )

        rounds.sort(key=lambda r: (r.get("round_number") or 0, r.get("id") or 0))

        all_matches: list[LocatorMatchEntry] = []
        for round_info in rounds:
            round_id = round_info.get("id")
            if not round_id:
                continue

            round_payload = self.fetch_round_matches(round_id)
            for match_payload in round_payload.get("matches") or []:
                p1, p2 = self._extract_player_names(match_payload)
                winner_name = self._winner_name(match_payload, p1, p2)

                is_draw = bool(match_payload.get("match_is_intentional_draw") or match_payload.get("match_is_unintentional_draw"))
                is_bye = bool(match_payload.get("match_is_bye"))

                all_matches.append(
                    LocatorMatchEntry(
                        source_match_id=str(match_payload.get("id")),
                        source_round_id=str(round_id),
                        round_number=parse_int(str(round_info.get("round_number"))),
                        table_number=parse_int(str(match_payload.get("table_number"))),
                        player1_name=p1,
                        player2_name=p2,
                        winner_name=winner_name,
                        is_draw=is_draw,
                        is_bye=is_bye,
                        games_won_by_winner=parse_int(str(match_payload.get("games_won_by_winner"))),
                        games_won_by_loser=parse_int(str(match_payload.get("games_won_by_loser"))),
                        games_drawn=parse_int(str(match_payload.get("games_drawn"))),
                        metadata=match_payload,
                    )
                )

        format_name = None
        gameplay_format = event.get("gameplay_format")
        if isinstance(gameplay_format, dict):
            format_name = gameplay_format.get("name")
        if not format_name:
            format_name = event.get("event_format")

        return LocatorEventPayload(
            source_event_id=event_id,
            source_url=source_url,
            name=event.get("name") or f"Event {event_id}",
            event_date=str(parse_date(event.get("start_datetime"))),
            format_name=format_name,
            tournament_size=event.get("starting_player_count") or event.get("capacity"),
            rounds=rounds,
            matches=all_matches,
        )
