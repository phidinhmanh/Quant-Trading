"""V-Quant Pipeline configuration.

Centralizes all settings: VN30 symbols, database connection,
data paths, and extraction parameters.
"""

from pathlib import Path

from pydantic import computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ─── PostgreSQL ───────────────────────────────────────
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_user: str = "vquant"
    postgres_password: str = "vquant_secret"
    postgres_db: str = "vquant_db"

    # ─── Data Paths ───────────────────────────────────────
    bronze_dir: str = "data/bronze"
    silver_dir: str = "data/silver"

    # ─── Extraction ───────────────────────────────────────
    history_years: int = 5
    api_delay_seconds: float = 3.5

    @computed_field  # type: ignore[prop-decorator]
    @property
    def database_url(self) -> str:
        return (
            f"postgresql://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @computed_field  # type: ignore[prop-decorator]
    @property
    def bronze_path(self) -> Path:
        path = PROJECT_ROOT / self.bronze_dir
        path.mkdir(parents=True, exist_ok=True)
        return path

    @computed_field  # type: ignore[prop-decorator]
    @property
    def silver_path(self) -> Path:
        path = PROJECT_ROOT / self.silver_dir
        path.mkdir(parents=True, exist_ok=True)
        return path


# VN30 component stocks (as of 2026)
VN30_SYMBOLS: list[str] = [
    "ACB",
    "BCM",
    "BID",
    "BVH",
    "CTG",
    "FPT",
    "GAS",
    "GVR",
    "HDB",
    "HPG",
    "MBB",
    "MSN",
    "MWG",
    "PLX",
    "POW",
    "SAB",
    "SHB",
    "SSB",
    "SSI",
    "STB",
    "TCB",
    "TPB",
    "VCB",
    "VHM",
    "VIB",
    "VIC",
    "VJC",
    "VNM",
    "VPB",
    "VRE",
]

settings = Settings()
