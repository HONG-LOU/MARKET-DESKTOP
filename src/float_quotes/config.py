import json
from pathlib import Path
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from float_quotes.models import WatchTarget


class AppConfig(BaseModel):
    model_config = ConfigDict(validate_assignment=True)

    pos_x: int = 60
    pos_y: int = 60
    width: Annotated[int, Field(ge=460, le=900)] = 520
    opacity: Annotated[float, Field(ge=0.45, le=0.95)] = 0.84
    update_interval_sec: Annotated[int, Field(ge=1, le=30)] = 1
    locked: bool = False
    always_on_top: bool = True
    autostart: bool = False
    targets: list[WatchTarget] = [
        WatchTarget(symbol="BTC-USD", name="BTC", currency="USD"),
        WatchTarget(symbol="ETH-USD", name="ETH", currency="USD"),
        WatchTarget(symbol="SOL-USD", name="SOL", currency="USD"),
        WatchTarget(symbol="GC=F", name="黄金", market_symbol="XAUUSD", currency="USD"),
        WatchTarget(symbol="SI=F", name="白银", market_symbol="XAGUSD", currency="USD"),
        WatchTarget(symbol="000001.SS", name="上证指数", market_symbol="^SHC", currency="CNY"),
        WatchTarget(symbol="^GSPC", name="标普500", market_symbol="^SPX", currency="USD"),
        WatchTarget(symbol="^IXIC", name="纳斯达克", market_symbol="^NDQ", currency="USD"),
        WatchTarget(symbol="DX-Y.NYB", name="美元指数", market_symbol="DX.F", currency="USD"),
        WatchTarget(symbol="CL=F", name="WTI原油", market_symbol="CL.F", currency="USD"),
    ]


def _config_path() -> Path:
    app_data = Path.home() / "AppData" / "Roaming"
    root = app_data / "FloatQuotes"
    root.mkdir(parents=True, exist_ok=True)
    return root / "config.json"


def load_config() -> AppConfig:
    path = _config_path()
    if not path.exists():
        config = AppConfig()
        save_config(config)
        return config

    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        config = AppConfig.model_validate(raw)
        changed = False
        if config.update_interval_sec > 1:
            config.update_interval_sec = 1
            changed = True
        if config.width < 520:
            config.width = 520
            changed = True
        if changed:
            save_config(config)
        return config
    except Exception:
        config = AppConfig()
        save_config(config)
        return config


def save_config(config: AppConfig) -> None:
    path = _config_path()
    path.write_text(
        config.model_dump_json(indent=2, by_alias=True, exclude_none=True),
        encoding="utf-8",
    )
