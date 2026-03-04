from datetime import datetime

import requests

from float_quotes.models import QuoteBatch, QuoteItem, WatchTarget

SINA_QUOTE_API = "https://hq.sinajs.cn/list="
BINANCE_PRICE_API = "https://api.binance.com/api/v3/ticker/24hr"
TIMEOUT_SEC = 8

_BINANCE_SYMBOL_MAP: dict[str, str] = {
    "BTC-USD": "BTCUSDT",
    "ETH-USD": "ETHUSDT",
    "SOL-USD": "SOLUSDT",
}

_SINA_SYMBOL_MAP: dict[str, str] = {
    "GC=F": "hf_GC",
    "SI=F": "hf_SI",
    "000001.SS": "s_sh000001",
    "^GSPC": "gb_inx",
    "^IXIC": "gb_ixic",
    "DX-Y.NYB": "DINIW",
    "CL=F": "hf_CL",
}


class QuoteService:
    def __init__(self) -> None:
        self._session = requests.Session()
        self._session.headers.update(
            {
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/131.0.0.0 Safari/537.36"
                )
            }
        )

    def fetch(self, targets: list[WatchTarget]) -> QuoteBatch:
        sina_targets = [
            target for target in targets if target.symbol not in _BINANCE_SYMBOL_MAP
        ]
        sina_codes = [
            _SINA_SYMBOL_MAP[target.symbol]
            for target in sina_targets
            if target.symbol in _SINA_SYMBOL_MAP
        ]
        sina_data = self._fetch_from_sina(sina_codes)

        items: list[QuoteItem] = []
        for target in targets:
            if target.symbol in _BINANCE_SYMBOL_MAP:
                item = self._fallback_crypto(target)
            else:
                code = _SINA_SYMBOL_MAP.get(target.symbol)
                row = sina_data.get(code) if code is not None else None
                item = self._to_quote_item_from_sina(target, code, row)
            if item is not None:
                items.append(item)

        return QuoteBatch(
            items=items,
            updated_at_text=datetime.now().strftime("%H:%M:%S"),
        )

    def _fetch_from_sina(self, codes: list[str]) -> dict[str, list[str]]:
        if not codes:
            return {}

        unique_codes = list(dict.fromkeys(codes))
        try:
            response = self._session.get(
                f"{SINA_QUOTE_API}{','.join(unique_codes)}",
                headers={"Referer": "https://finance.sina.com.cn"},
                timeout=TIMEOUT_SEC,
            )
            response.raise_for_status()
            response.encoding = "gbk"
            raw_text = response.text
        except Exception:
            return {}

        mapped: dict[str, list[str]] = {}
        for line in raw_text.splitlines():
            if not line.startswith("var hq_str_"):
                continue
            prefix, _, payload = line.partition("=")
            code = prefix.replace("var hq_str_", "").strip()
            if not code:
                continue
            text = payload.strip().rstrip(";")
            if not text.startswith('"') or not text.endswith('"'):
                continue
            body = text[1:-1]
            if not body:
                continue
            mapped[code] = [part.strip() for part in body.split(",")]
        return mapped

    def _to_quote_item_from_sina(
        self, target: WatchTarget, code: str | None, row: list[str] | None
    ) -> QuoteItem | None:
        if code is None or row is None:
            return None

        try:
            if code.startswith("hf_"):
                price = float(row[0])
                prev_close = float(row[8]) if len(row) > 8 else 0.0
                if prev_close <= 0:
                    prev_close = float(row[7]) if len(row) > 7 else 0.0
                if prev_close <= 0:
                    return None
                change_percent = (price - prev_close) / prev_close * 100
            elif code.startswith("s_"):
                price = float(row[1])
                change_percent = float(row[3])
            elif code.startswith("gb_"):
                price = float(row[1])
                change_percent = float(row[2])
            elif code == "DINIW":
                price = float(row[1])
                prev_close = float(row[5])
                if prev_close <= 0:
                    return None
                change_percent = (price - prev_close) / prev_close * 100
            else:
                return None
        except (IndexError, TypeError, ValueError):
            return None

        return QuoteItem(
            symbol=target.symbol,
            name=target.name,
            price=price,
            change_percent=change_percent,
            currency=target.currency,
            source="sina",
        )

    def _fallback_crypto(self, target: WatchTarget) -> QuoteItem | None:
        binance_symbol = _BINANCE_SYMBOL_MAP.get(target.symbol)
        if binance_symbol is None:
            return None
        try:
            response = self._session.get(
                BINANCE_PRICE_API,
                params={"symbol": binance_symbol},
                timeout=TIMEOUT_SEC,
            )
            response.raise_for_status()
            payload = response.json()
            return QuoteItem(
                symbol=target.symbol,
                name=target.name,
                price=payload["lastPrice"],
                change_percent=payload["priceChangePercent"],
                currency=target.currency,
                source="binance",
            )
        except Exception:
            return None
