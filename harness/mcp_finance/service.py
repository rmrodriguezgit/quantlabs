from __future__ import annotations

from datetime import datetime, timedelta, timezone
from io import StringIO
from typing import Any
from urllib.request import urlopen

import pandas as pd
import yfinance as yf


DEFAULT_WATCHLIST = [
    {"ticker": "AAPL", "tipo": "acción", "sector": "tecnología"},
    {"ticker": "SPY", "tipo": "ETF", "sector": "índice S&P 500"},
    {"ticker": "BTC-USD", "tipo": "cripto", "sector": "criptomonedas"},
    {"ticker": "NVDA", "tipo": "acción", "sector": "semiconductores"},
    {"ticker": "QQQ", "tipo": "ETF", "sector": "Nasdaq 100"},
]


def _clean_ticker(ticker: str) -> str:
    value = str(ticker or "").strip().upper()
    if not value:
        raise ValueError("ticker requerido")
    return value




def _period_days(periodo: str) -> int:
    value = str(periodo or "3mo").lower()
    if value.endswith("mo"):
        return max(30, int(value[:-2] or 3) * 31)
    if value.endswith("y"):
        return max(365, int(value[:-1] or 1) * 365)
    if value.endswith("d"):
        return max(5, int(value[:-1] or 30))
    return 93


def _download_market_data(ticker: str, periodo: str = "3mo") -> pd.DataFrame:
    if ticker in {"BTC-USD", "BTCUSDT", "BTC"}:
        try:
            return _download_binance_daily("BTCUSDT", max(20, _period_days(periodo)))
        except Exception:
            pass
    if ticker in {"ETH-USD", "ETHUSDT", "ETH"}:
        try:
            return _download_binance_daily("ETHUSDT", max(20, _period_days(periodo)))
        except Exception:
            pass
    try:
        df = _download_stooq_daily(ticker, max(20, _period_days(periodo)))
        if not df.empty:
            return df
    except Exception:
        pass
    try:
        df = yf.download(ticker, period=periodo, interval="1d", progress=False, auto_adjust=False, threads=False, timeout=8)
        if not df.empty:
            return df
    except Exception:
        pass
    return pd.DataFrame()


def _download_binance_daily(symbol: str, limit: int) -> pd.DataFrame:
    url = f"https://api.binance.com/api/v3/klines?symbol={symbol}&interval=1d&limit={min(limit, 1000)}"
    with urlopen(url, timeout=12) as response:
        rows = json_loads(response.read().decode("utf-8"))
    data = []
    for row in rows:
        data.append({
            "Date": datetime.fromtimestamp(row[0] / 1000, tz=timezone.utc).date(),
            "Open": float(row[1]),
            "High": float(row[2]),
            "Low": float(row[3]),
            "Close": float(row[4]),
            "Volume": float(row[5]),
        })
    if not data:
        return pd.DataFrame()
    return pd.DataFrame(data).set_index(pd.to_datetime([item["Date"] for item in data]))


def _download_stooq_daily(ticker: str, days: int) -> pd.DataFrame:
    symbol = ticker.lower()
    if "." not in symbol and not symbol.startswith("^"):
        symbol = f"{symbol}.us"
    end = datetime.now(timezone.utc).date()
    start = end - timedelta(days=days + 10)
    url = f"https://stooq.com/q/d/l/?s={symbol}&d1={start:%Y%m%d}&d2={end:%Y%m%d}&i=d"
    with urlopen(url, timeout=12) as response:
        csv = response.read().decode("utf-8")
    df = pd.read_csv(StringIO(csv))
    if df.empty or "Close" not in df:
        return pd.DataFrame()
    df["Date"] = pd.to_datetime(df["Date"])
    return df.set_index("Date")


def json_loads(text: str) -> Any:
    import json
    return json.loads(text)


def obtener_precio_actual(ticker: str) -> dict[str, Any]:
    ticker = _clean_ticker(ticker)
    data = _download_market_data(ticker, "5d")
    if data.empty:
        return {"error": f"No se encontraron datos para {ticker}"}
    cierre_hoy = float(data["Close"].iloc[-1].item())
    cierre_ayer = float(data["Close"].iloc[-2].item()) if len(data) > 1 else cierre_hoy
    variacion_pct = ((cierre_hoy - cierre_ayer) / cierre_ayer) * 100 if cierre_ayer else 0
    return {
        "ticker": ticker,
        "precio": round(cierre_hoy, 4),
        "variacion_pct_1d": round(variacion_pct, 2),
        "fecha": str(data.index[-1].date()),
    }


def calcular_indicadores_tecnicos(ticker: str, periodo: str = "3mo") -> dict[str, Any]:
    ticker = _clean_ticker(ticker)
    periodo = str(periodo or "3mo")
    df = _download_market_data(ticker, periodo)
    if df.empty or len(df) < 20:
        return {"error": f"Datos insuficientes para {ticker} en el periodo {periodo}"}
    close = df["Close"].squeeze()
    sma20 = close.rolling(20).mean()
    ema12 = close.ewm(span=12, adjust=False).mean()
    delta = close.diff()
    ganancia = delta.clip(lower=0).rolling(14).mean()
    perdida = (-delta.clip(upper=0)).rolling(14).mean()
    rs = ganancia / perdida
    rsi = 100 - (100 / (1 + rs))
    std20 = close.rolling(20).std()
    banda_sup = sma20 + 2 * std20
    banda_inf = sma20 - 2 * std20
    ultimo = -1
    rsi_value = float(rsi.iloc[ultimo])
    return {
        "ticker": ticker,
        "periodo": periodo,
        "precio_actual": round(float(close.iloc[ultimo]), 4),
        "sma_20": round(float(sma20.iloc[ultimo]), 4),
        "ema_12": round(float(ema12.iloc[ultimo]), 4),
        "rsi_14": round(rsi_value, 2),
        "bollinger_superior": round(float(banda_sup.iloc[ultimo]), 4),
        "bollinger_inferior": round(float(banda_inf.iloc[ultimo]), 4),
        "interpretacion_rsi": (
            "sobrecompra (posible corrección)" if rsi_value > 70 else
            "sobreventa (posible rebote)" if rsi_value < 30 else
            "zona neutral"
        ),
    }


def comparar_activos(tickers: list[str], periodo: str = "6mo") -> dict[str, Any]:
    periodo = str(periodo or "6mo")
    resultados: dict[str, Any] = {}
    for raw in tickers or []:
        ticker = _clean_ticker(raw)
        df = _download_market_data(ticker, periodo)
        if df.empty:
            resultados[ticker] = {"error": "sin datos"}
            continue
        precio_inicial = float(df["Close"].iloc[0].item())
        precio_final = float(df["Close"].iloc[-1].item())
        rendimiento = ((precio_final - precio_inicial) / precio_inicial) * 100 if precio_inicial else 0
        resultados[ticker] = {"rendimiento_pct": round(rendimiento, 2), "precio_final": round(precio_final, 4)}
    return {"periodo": periodo, "resultados": resultados}


def catalogo_activos() -> list[dict[str, str]]:
    return DEFAULT_WATCHLIST


def hora_servidor() -> str:
    return datetime.now(timezone.utc).isoformat()


def prompt_analisis_tecnico(ticker: str) -> str:
    ticker = _clean_ticker(ticker)
    return (
        f"Actúa como analista técnico cuantitativo. Para {ticker}, usa el precio, "
        "SMA, EMA, RSI y Bollinger. Separa datos, interpretación, postura y riesgo principal. "
        "No des recomendación personalizada de inversión."
    )
