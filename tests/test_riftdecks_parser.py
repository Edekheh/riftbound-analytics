from riftbound_analytics.scrapers.riftdecks import RiftDecksScraper


SAMPLE_TOURNAMENT = """
Title: Riftbound Regional Qualifier - Las Vegas - Final Standings @ UVS Games Riftbound Top Decks

Players

 1,670 Players

Date

 3/1/26

| Rank | Legend | Name | Meta | Archetype | Price | Spiciness |  |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **1st** 15-1-1 |  | [**Draven, Glorious Executioner**](https://riftdecks.com/riftbound-metagame/deck-draven-glorious-executioner-94368) by Sаmdshermаn | Spiritforged Constructed | ![Image] | $536.75 | 32% |  |
| **Top8** 11-2-1 |  | [**Irelia, Blade Dancer**](https://riftdecks.com/riftbound-metagame/deck-irelia-blade-dancer-94391) by DeluxePhilCheeze | Spiritforged Constructed | ![Image] | $281.08 | 36% |  |
"""


SAMPLE_DECK = """
Title: Draven, Glorious Executioner by Samdsherman

1st at Riftbound Regional Qualifier - Las Vegas - Final Standings 1670 players on  2026-03-01
"""


def test_parse_tournament_rows() -> None:
    scraper = RiftDecksScraper(timeout_seconds=5)
    payload = scraper.parse_tournament(SAMPLE_TOURNAMENT, "https://riftdecks.com/riftbound-tournaments/sample-5163")

    assert payload.source_event_id == "5163"
    assert payload.tournament_size == 1670
    assert payload.format_name == "Constructed"
    assert len(payload.decks) == 2

    first = payload.decks[0]
    assert first.player_name == "Sаmdshermаn"
    assert first.legend_name == "Draven, Glorious Executioner"
    assert first.champion_name == "Draven"
    assert first.placement_label == "1st"
    assert first.placement_rank == 1
    assert first.wins == 15
    assert first.losses == 1
    assert first.draws == 1


def test_parse_deck_summary() -> None:
    scraper = RiftDecksScraper(timeout_seconds=5)
    details = scraper.parse_deck(SAMPLE_DECK)

    assert details.legend_name == "Draven, Glorious Executioner"
    assert details.champion_name == "Draven"
    assert details.placement_label == "1st"
    assert details.tournament_size == 1670
    assert details.event_date == "2026-03-01"
