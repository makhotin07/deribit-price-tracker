import os
from dataclasses import dataclass
from typing import Self


@dataclass(frozen=True, slots=True)
class Settings:
    database_url: str = "postgresql+psycopg://prices:prices@127.0.0.1:5432/prices"
    deribit_url: str = "https://www.deribit.com"

    @classmethod
    def from_env(cls) -> Self:
        defaults = cls()
        return cls(
            database_url=os.getenv("DATABASE_URL", defaults.database_url),
            deribit_url=os.getenv("DERIBIT_URL", defaults.deribit_url),
        )
