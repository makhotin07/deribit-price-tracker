import asyncio
import json
from decimal import Decimal, InvalidOperation
from functools import partial

import aiohttp

from price_tracker.domain import Ticker


class DeribitError(Exception):
    """Deribit was unavailable or returned an invalid price."""


class DeribitClient:
    def __init__(self, base_url: str, timeout: float = 8) -> None:
        self.url = base_url.rstrip("/") + "/api/v2/public/get_index_price"
        self.timeout = aiohttp.ClientTimeout(total=timeout)

    async def get_prices(self) -> dict[Ticker, Decimal]:
        try:
            async with (
                aiohttp.ClientSession(timeout=self.timeout) as session,
                asyncio.TaskGroup() as requests,
            ):
                tasks = {
                    ticker: requests.create_task(self._get_price(session, ticker))
                    for ticker in Ticker
                }
        except* DeribitError as errors:
            raise DeribitError(str(errors.exceptions[0])) from errors
        return {ticker: task.result() for ticker, task in tasks.items()}

    async def _get_price(
        self, session: aiohttp.ClientSession, ticker: Ticker
    ) -> Decimal:
        try:
            async with session.get(self.url, params={"index_name": ticker}) as response:
                response.raise_for_status()
                payload = await response.json(
                    loads=partial(json.loads, parse_float=Decimal)
                )
            price = Decimal(payload["result"]["index_price"])
            if not price.is_finite() or price <= 0:
                raise ValueError("Index price must be positive and finite")
            return price
        except (
            aiohttp.ClientError,
            TimeoutError,
            ValueError,
            TypeError,
            KeyError,
            InvalidOperation,
        ) as exc:
            raise DeribitError(
                f"Could not fetch index price for {ticker}: {exc}"
            ) from exc
