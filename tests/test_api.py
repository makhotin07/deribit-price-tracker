from datetime import UTC, datetime
from decimal import Decimal
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from price_tracker.api import QuoteReader, create_app
from price_tracker.domain import Quote, Ticker


@pytest.fixture
def api():
    repository = Mock(spec=QuoteReader)
    with TestClient(create_app(repository)) as client:
        yield client, repository


@pytest.mark.parametrize("route", ["/prices", "/prices/latest", "/prices/by-date"])
@pytest.mark.parametrize(
    "params", [{"date": "2026-12-02"}, {"date": "2026-12-02", "ticker": "xrp_usd"}]
)
def test_every_endpoint_requires_a_supported_ticker(api, route, params):
    client, repository = api
    assert client.get(route, params=params).status_code == 422
    assert not repository.mock_calls


def test_history_serializes_decimal_and_unix_timestamp(api):
    client, repository = api
    repository.history.return_value = [
        Quote(Ticker.BTC_USD, Decimal("60123.45"), 1796169600)
    ]

    response = client.get("/prices", params={"ticker": "btc_usd"})

    assert response.status_code == 200
    assert response.json() == [
        {"ticker": "btc_usd", "price": "60123.45", "timestamp": 1796169600},
    ]
    repository.history.assert_called_once_with(Ticker.BTC_USD)


def test_latest_returns_quote(api):
    client, repository = api
    repository.latest.return_value = Quote(
        Ticker.ETH_USD, Decimal("2000.00001"), 1796169600
    )
    response = client.get("/prices/latest?ticker=eth_usd")
    assert response.status_code == 200
    assert response.json() == {
        "ticker": "eth_usd",
        "price": "2000.00001",
        "timestamp": 1796169600,
    }
    repository.latest.assert_called_once_with(Ticker.ETH_USD)


def test_latest_returns_404_for_missing_price(api):
    client, repository = api
    repository.latest.return_value = None
    assert client.get("/prices/latest?ticker=eth_usd").status_code == 404


def test_date_filters_by_utc_calendar_day(api):
    client, repository = api
    repository.history.return_value = []

    response = client.get("/prices/by-date?ticker=eth_usd&date=2026-12-02")

    assert response.status_code == 200
    assert response.json() == []
    start = int(datetime(2026, 12, 2, tzinfo=UTC).timestamp())
    end = int(datetime(2026, 12, 3, tzinfo=UTC).timestamp())
    repository.history.assert_called_once_with(Ticker.ETH_USD, start, end)


@pytest.mark.parametrize(
    "date", ["", "2026-02-29", "1796169600", "2026-12-02T00:00:00Z"]
)
def test_by_date_rejects_missing_or_invalid_date(api, date):
    client, repository = api
    params = {"ticker": "eth_usd"}
    if date:
        params["date"] = date
    assert client.get("/prices/by-date", params=params).status_code == 422
    repository.history.assert_not_called()
