# Pydantic BaseSettings — env vars
from __future__ import annotations
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    duckdb_path: str = Field("data/duckdb/stocklens.duckdb")
    anthropic_api_key: str = Field("")
    anthropic_model: str = Field("claude-sonnet-4-20250514")
    telegram_bot_token: str = Field("")
    telegram_chat_id: str = Field("")
    vnstock_api_key: str = Field("")        # Community: 60 req/phút | Guest: 20 req/phút
    moomoo_host: str = Field("127.0.0.1")
    moomoo_port: int = Field(11111)
    vn_benchmark: str = Field("VNINDEX")
    us_benchmark: str = Field("SPY")
    vn_risk_free_rate: float = Field(0.048)
    us_risk_free_rate: float = Field(0.043)
    top_n_signals: int = Field(10)
    swing_weight: float = Field(0.40)
    position_weight: float = Field(0.60)
    hurst_lookback_days: int = Field(252)
    hurst_min_data_points: int = Field(252)
    enable_llm_explanations: bool = Field(True)
    enable_telegram: bool = Field(True)

    # Backtest / OOS validation (csv strings parse ở harness để giữ pydantic đơn giản)
    backtest_initial_capital: float = Field(100_000_000)   # VND
    backtest_commission_bps: str = Field("0,35")            # 0 = edge thuần; 35 = round-trip VN
    backtest_holding_periods: str = Field("10,21,46")       # phiên: 2 tuần / 1 tháng / holdout


settings = Settings()