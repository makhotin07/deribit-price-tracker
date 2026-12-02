from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import date
from decimal import Decimal
from re import fullmatch
from typing import Annotated, Protocol

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, BeforeValidator

from price_tracker.config import Settings
from price_tracker.domain import Quote, Ticker
from price_tracker.storage import QuoteRepository, make_engine


class QuoteReader(Protocol):
    def history(
        self, ticker: Ticker, since: int | None = None, until: int | None = None
    ) -> list[Quote]: ...

    def latest(self, ticker: Ticker) -> Quote | None: ...


def parse_iso_date(value: str) -> date:
    if not fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError("Use a UTC calendar date in YYYY-MM-DD format")
    return date.fromisoformat(value)


class QuoteResponse(BaseModel):
    ticker: Ticker
    price: Decimal
    timestamp: int


def create_app(repository: QuoteReader | None = None) -> FastAPI:
    engine = None
    if repository is None:
        engine = make_engine(Settings.from_env())
        repository = QuoteRepository(engine)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        try:
            yield
        finally:
            if engine is not None:
                engine.dispose()

    app = FastAPI(title="Deribit Index Prices", version="1.0.0", lifespan=lifespan)

    # Keep factory dependencies local so independent app instances can use different stores.
    @app.get("/prices", response_model=list[QuoteResponse], summary="List saved prices")
    def history(ticker: Annotated[Ticker, Query()]) -> list[Quote]:
        return repository.history(ticker)

    @app.get(
        "/prices/latest",
        response_model=QuoteResponse,
        summary="Get the newest price",
        responses={404: {"description": "No price has been collected for this ticker"}},
    )
    def latest(ticker: Annotated[Ticker, Query()]) -> Quote:
        quote = repository.latest(ticker)
        if quote is None:
            raise HTTPException(404, "No prices collected for this ticker")
        return quote

    @app.get(
        "/prices/by-date",
        response_model=list[QuoteResponse],
        summary="List prices for a UTC date",
    )
    def by_date(
        ticker: Annotated[Ticker, Query()],
        day: Annotated[
            date,
            BeforeValidator(parse_iso_date),
            Query(alias="date", description="UTC calendar date, YYYY-MM-DD"),
        ],
    ) -> list[Quote]:
        start = (day - date(1970, 1, 1)).days * 86_400
        return repository.history(ticker, start, start + 86_400)

    return app
