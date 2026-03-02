from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable, Optional

import requests

from ..utils import infer_champion, parse_date, parse_int, parse_record, placement_to_rank


TOURNAMENT_ROW_RE = re.compile(
    r"^\|\s+\*\*(?P<placement>[^*]+)\*\*\s*(?P<record>\d+\s*-\s*\d+\s*-\s*\d+)?\s*\|\s+\|\s+\[\*\*(?P<legend>.+?)\*\*\]\((?P<deck_url>https?://[^)]+)\)\s+by\s+(?P<player>[^|]+?)\s+\|",
    re.IGNORECASE,
)
DECK_ID_RE = re.compile(r"-(\d+)$")


@dataclass
class RiftDeckEntry:
    deck_url: str
    deck_id: Optional[str]
    deck_name: str
    player_name: str
    legend_name: str
    champion_name: Optional[str]
    placement_label: str
    placement_rank: Optional[int]
    wins: Optional[int]
    losses: Optional[int]
    draws: Optional[int]
    event_size: Optional[int]


@dataclass
class RiftTournamentPayload:
    name: str
    event_date: Optional[str]
    format_name: Optional[str]
    tournament_size: Optional[int]
    location: Optional[str]
    source_event_id: Optional[str]
    source_url: str
    decks: list[RiftDeckEntry]


@dataclass
class RiftDeckDetails:
    legend_name: Optional[str]
    champion_name: Optional[str]
    player_name: Optional[str]
    placement_label: Optional[str]
    tournament_name: Optional[str]
    tournament_size: Optional[int]
    event_date: Optional[str]


class RiftDecksScraper:
    def __init__(self, timeout_seconds: int = 30, use_mirror: bool = True):
        self.timeout_seconds = timeout_seconds
        self.use_mirror = use_mirror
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
    def _mirror_url(url: str) -> str:
        normalized = url.strip()
        normalized = re.sub(r"^https?://", "", normalized)
        return f"https://r.jina.ai/http://{normalized}"

    @staticmethod
    def _extract_source_event_id(url: str) -> Optional[str]:
        match = re.search(r"-(\d+)$", url.rstrip("/"))
        if match:
            return match.group(1)
        return None

    def fetch_markdown(self, url: str) -> str:
        target = self._mirror_url(url) if self.use_mirror else url
        response = self.session.get(target, timeout=self.timeout_seconds)
        response.raise_for_status()
        return response.text

    def parse_tournament(self, markdown: str, source_url: str) -> RiftTournamentPayload:
        title_match = re.search(r"^Title:\s*(.+?)\s*\|\s*riftDecks\.com", markdown, re.MULTILINE)
        title = title_match.group(1).strip() if title_match else "Unknown RiftDecks Event"

        players_match = re.search(r"([\d,]+)\s+Players", markdown, re.IGNORECASE)
        tournament_size = parse_int(players_match.group(1) if players_match else None)

        date_match = re.search(r"\bDate\s+([0-9]{1,2}/[0-9]{1,2}/[0-9]{2,4})\b", markdown)
        if not date_match:
            date_match = re.search(r"on\s+(\d{4}-\d{2}-\d{2})", markdown)

        format_match = re.search(r"\b(Constructed|Draft|Sealed)\b", markdown, re.IGNORECASE)
        format_name = format_match.group(1).capitalize() if format_match else None

        location_match = re.search(r"\n\*\*(United States|Canada|Mexico|[A-Za-z ]+)\*\*\n\n\|", markdown)
        location = location_match.group(1).strip() if location_match else None

        deck_entries: list[RiftDeckEntry] = []
        seen_urls: set[str] = set()

        for line in markdown.splitlines():
            row_match = TOURNAMENT_ROW_RE.search(line)
            if not row_match:
                continue

            deck_url = row_match.group("deck_url").strip()
            if deck_url in seen_urls:
                continue

            seen_urls.add(deck_url)
            placement_label = row_match.group("placement").strip()
            wins, losses, draws = parse_record(row_match.group("record"))
            legend_name = row_match.group("legend").strip()
            player_name = row_match.group("player").strip()
            deck_id_match = DECK_ID_RE.search(deck_url.rstrip("/"))

            deck_entries.append(
                RiftDeckEntry(
                    deck_url=deck_url,
                    deck_id=deck_id_match.group(1) if deck_id_match else None,
                    deck_name=legend_name,
                    player_name=player_name,
                    legend_name=legend_name,
                    champion_name=infer_champion(legend_name),
                    placement_label=placement_label,
                    placement_rank=placement_to_rank(placement_label),
                    wins=wins,
                    losses=losses,
                    draws=draws,
                    event_size=tournament_size,
                )
            )

        return RiftTournamentPayload(
            name=title,
            event_date=str(parse_date(date_match.group(1))) if date_match else None,
            format_name=format_name,
            tournament_size=tournament_size,
            location=location,
            source_event_id=self._extract_source_event_id(source_url),
            source_url=source_url,
            decks=deck_entries,
        )

    def scrape_tournament(self, source_url: str) -> RiftTournamentPayload:
        markdown = self.fetch_markdown(source_url)
        return self.parse_tournament(markdown, source_url=source_url)

    def parse_deck(self, markdown: str) -> RiftDeckDetails:
        legend_match = re.search(r"^Title:\s*(.+?)\s+by\s+", markdown, re.MULTILINE)
        player_match = re.search(r"^Title:\s*.+?\s+by\s+(.+)$", markdown, re.MULTILINE)

        summary_match = re.search(
            r"(?P<placement>Top\d+|\d+(?:st|nd|rd|th))\s+at\s+(?P<event>.+?)\s+(?P<size>[\d,]+)\s+players\s+on\s+(?P<date>\d{4}-\d{2}-\d{2})",
            markdown,
            re.IGNORECASE,
        )

        legend_name = legend_match.group(1).strip() if legend_match else None

        return RiftDeckDetails(
            legend_name=legend_name,
            champion_name=infer_champion(legend_name),
            player_name=player_match.group(1).strip() if player_match else None,
            placement_label=summary_match.group("placement") if summary_match else None,
            tournament_name=summary_match.group("event").strip() if summary_match else None,
            tournament_size=parse_int(summary_match.group("size") if summary_match else None),
            event_date=summary_match.group("date") if summary_match else None,
        )

    def enrich_decks_from_pages(self, deck_entries: Iterable[RiftDeckEntry]) -> list[RiftDeckEntry]:
        enriched: list[RiftDeckEntry] = []
        for entry in deck_entries:
            try:
                markdown = self.fetch_markdown(entry.deck_url)
                details = self.parse_deck(markdown)
                enriched.append(
                    RiftDeckEntry(
                        deck_url=entry.deck_url,
                        deck_id=entry.deck_id,
                        deck_name=details.legend_name or entry.deck_name,
                        player_name=details.player_name or entry.player_name,
                        legend_name=details.legend_name or entry.legend_name,
                        champion_name=details.champion_name or entry.champion_name,
                        placement_label=details.placement_label or entry.placement_label,
                        placement_rank=placement_to_rank(details.placement_label)
                        if details.placement_label
                        else entry.placement_rank,
                        wins=entry.wins,
                        losses=entry.losses,
                        draws=entry.draws,
                        event_size=details.tournament_size or entry.event_size,
                    )
                )
            except requests.RequestException:
                enriched.append(entry)

        return enriched
