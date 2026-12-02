import asyncio
import sys

from celery import Celery
from celery.schedules import crontab
from sqlalchemy.exc import OperationalError

from price_tracker.collector import PriceCollector
from price_tracker.config import Settings
from price_tracker.deribit import DeribitClient, DeribitError
from price_tracker.storage import QuoteRepository, make_engine


def create_celery(settings: Settings) -> Celery:
    app = Celery("price_tracker", broker=f"sqla+{settings.database_url}")
    app.conf.update(
        timezone="UTC",
        task_ignore_result=True,
        worker_enable_remote_control=False,
        beat_schedule={
            "collect-index-prices-every-minute": {
                "task": "price_tracker.collect_prices",
                "schedule": crontab(),
                "options": {"expires": 55},
            }
        },
    )
    engine = make_engine(settings)
    collector = PriceCollector(
        DeribitClient(settings.deribit_url), QuoteRepository(engine)
    )

    @app.task(
        name="price_tracker.collect_prices",
        autoretry_for=(DeribitError, OperationalError),
        retry_backoff=5,
        retry_jitter=False,
        retry_kwargs={"max_retries": 2},
    )
    def collect_prices() -> None:
        asyncio.run(collector.collect())

    return app


if __name__ == "__main__":
    create_celery(Settings.from_env()).start(sys.argv[1:])
