from collections.abc import Sequence
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Computed,
    Index,
    Numeric,
    String,
    create_engine,
    select,
)
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

from price_tracker.config import Settings
from price_tracker.domain import Quote, Ticker


class Base(DeclarativeBase):
    pass


class QuoteRow(Base):
    __tablename__ = "quotes"
    __table_args__ = (
        CheckConstraint("ticker IN ('btc_usd', 'eth_usd')"),
        CheckConstraint("price > 0"),
        CheckConstraint("timestamp >= 0"),
        Index("ix_quotes_ticker_timestamp", "ticker", "timestamp"),
    )

    ticker: Mapped[str] = mapped_column(String(7), primary_key=True)
    minute: Mapped[int] = mapped_column(
        BigInteger, Computed("timestamp / 60", persisted=True), primary_key=True
    )
    price: Mapped[Decimal] = mapped_column(Numeric)
    timestamp: Mapped[int] = mapped_column(BigInteger)

    def to_quote(self) -> Quote:
        return Quote(Ticker(self.ticker), self.price, self.timestamp)


class QuoteRepository:
    def __init__(self, engine: Engine) -> None:
        self.sessions = sessionmaker(engine)

    def save_batch(self, quotes: Sequence[Quote]) -> None:
        values = [
            {"ticker": quote.ticker, "price": quote.price, "timestamp": quote.timestamp}
            for quote in quotes
        ]
        statement = (
            insert(QuoteRow)
            .values(values)
            .on_conflict_do_nothing(index_elements=[QuoteRow.ticker, QuoteRow.minute])
        )
        with self.sessions.begin() as session:
            session.execute(statement)

    def history(
        self, ticker: Ticker, since: int | None = None, until: int | None = None
    ) -> list[Quote]:
        statement = select(QuoteRow).where(QuoteRow.ticker == ticker)
        if since is not None:
            statement = statement.where(QuoteRow.timestamp >= since)
        if until is not None:
            statement = statement.where(QuoteRow.timestamp < until)
        with self.sessions() as session:
            return [
                row.to_quote()
                for row in session.scalars(
                    statement.order_by(QuoteRow.timestamp.desc())
                )
            ]

    def latest(self, ticker: Ticker) -> Quote | None:
        statement = (
            select(QuoteRow)
            .where(QuoteRow.ticker == ticker)
            .order_by(QuoteRow.timestamp.desc())
            .limit(1)
        )
        with self.sessions() as session:
            row = session.scalar(statement)
            return row.to_quote() if row is not None else None


def make_engine(settings: Settings) -> Engine:
    return create_engine(settings.database_url, pool_pre_ping=True)


if __name__ == "__main__":
    engine = make_engine(Settings.from_env())
    try:
        Base.metadata.create_all(engine)
    finally:
        engine.dispose()
