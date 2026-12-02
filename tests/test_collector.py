import asyncio
from decimal import Decimal
from unittest.mock import Mock

import pytest

from price_tracker.collector import PriceCollector, PriceSource, QuoteWriter
from price_tracker.deribit import DeribitError
from price_tracker.domain import Quote, Ticker


def test_collector_writes_both_tickers_in_one_batch():
    source = Mock(spec=PriceSource)
    writer = Mock(spec=QuoteWriter)
    source.get_prices.return_value = {
        Ticker.BTC_USD: Decimal("60500.35"),
        Ticker.ETH_USD: Decimal("2066.75"),
    }

    asyncio.run(PriceCollector(source, writer, clock=lambda: 1796169600.13).collect())

    source.get_prices.assert_awaited_once()
    writer.save_batch.assert_called_once_with(
        [
            Quote(Ticker.BTC_USD, Decimal("60500.35"), 1796169600),
            Quote(Ticker.ETH_USD, Decimal("2066.75"), 1796169600),
        ]
    )


def test_upstream_error_leaves_storage_untouched():
    source = Mock(spec=PriceSource)
    writer = Mock(spec=QuoteWriter)
    source.get_prices.side_effect = DeribitError("exchange unavailable")

    with pytest.raises(DeribitError, match="exchange unavailable"):
        asyncio.run(PriceCollector(source, writer).collect())

    writer.save_batch.assert_not_called()
