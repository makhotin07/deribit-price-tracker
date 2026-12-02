import asyncio
from decimal import Decimal

import pytest
from aiohttp import web

from price_tracker.deribit import DeribitClient, DeribitError
from price_tracker.domain import Ticker


async def query_local_exchange(eth_payload: str) -> dict[Ticker, Decimal]:
    async def index_price(request: web.Request) -> web.Response:
        price = {"btc_usd": "72501.123456789012345", "eth_usd": eth_payload}
        ticker = request.query["index_name"]
        return web.Response(
            text='{"result":{"index_price":' + price[ticker] + "}}",
            content_type="application/json",
        )

    app = web.Application()
    app.router.add_get("/api/v2/public/get_index_price", index_price)
    runner = web.AppRunner(app)
    await runner.setup()
    try:
        await web.TCPSite(runner, "127.0.0.1", 0).start()
        port = runner.addresses[0][1]
        return await DeribitClient(f"http://127.0.0.1:{port}").get_prices()
    finally:
        await runner.cleanup()


def test_deribit_uses_index_price_without_float_rounding():
    assert asyncio.run(query_local_exchange("1900.20")) == {
        Ticker.BTC_USD: Decimal("72501.123456789012345"),
        Ticker.ETH_USD: Decimal("1900.20"),
    }


def test_deribit_rejects_non_positive_price():
    with pytest.raises(DeribitError, match="eth_usd"):
        asyncio.run(query_local_exchange("0"))
