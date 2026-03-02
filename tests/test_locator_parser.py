from riftbound_analytics.scrapers.locator import LocatorScraper


def test_extract_event_id() -> None:
    assert LocatorScraper.extract_event_id("https://locator.riftbound.uvsgames.com/events/365709") == "365709"


def test_player_and_winner_extraction() -> None:
    payload = {
        "id": 100,
        "winning_player": 2,
        "player_match_relationships": [
            {"id": 10, "player_order": 2, "player": {"id": 2, "best_identifier": "Player Two"}},
            {"id": 9, "player_order": 1, "player": {"id": 1, "best_identifier": "Player One"}},
        ],
    }

    p1, p2 = LocatorScraper._extract_player_names(payload)
    winner = LocatorScraper._winner_name(payload, p1, p2)

    assert p1 == "Player One"
    assert p2 == "Player Two"
    assert winner == "Player Two"
