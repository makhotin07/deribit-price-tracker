from collections.abc import Callable, Sequence
from decimal import Decimal
from time import time
from typing import Protocol

from price_tracker.domain import Quote, Ticker


class PriceSource(Protocol):
    async def get_prices(self) -> dict[Ticker, Decimal]: ...


class QuoteWriter(Protocol):
    def save_batch(self, quotes: Sequence[Quote]) -> None: ...


class PriceCollector:
    def __init__(
        self,
        source: PriceSource,
        writer: QuoteWriter,
        clock: Callable[[], float] = time,
    ) -> None:
        self.source = source
        self.writer = writer
        self.clock = clock

    async def collect(self) -> None:
        timestamp = int(self.clock())
        prices = await self.source.get_prices()
        self.writer.save_batch(
            [Quote(ticker, prices[ticker], timestamp) for ticker in Ticker]
        )
