# ============================================================
# BLACK PYRAMID v2018.9 — SCHOOL-SPECIFIC STRUCTURAL STOP LOSS / INDEPENDENT SETUP ENGINES
# Institutional Analysis Terminal
# ============================================================




import os
import base64
import logging
import warnings
from pathlib import Path
from datetime import datetime, timedelta, timezone
import concurrent.futures
import time
import math




import numpy as np
import pandas as pd
import requests
import streamlit as st
import yfinance as yf
import plotly.graph_objects as go




logging.getLogger("yfinance").setLevel(logging.CRITICAL)
logging.getLogger("peewee").setLevel(logging.CRITICAL)
logging.getLogger("urllib3").setLevel(logging.CRITICAL)
warnings.filterwarnings("ignore", category=FutureWarning)
warnings.filterwarnings("ignore", message=".*possibly delisted.*")
warnings.filterwarnings("ignore", message=".*No data found.*")
warnings.filterwarnings("ignore", message=".*Expecting value.*")








# ============================================================
# APP CONFIG
# ============================================================




APP_VERSION = "v2020-SMC-VP-FUNDAMENTAL-ONLY"




# Fixed target measured in broker-style points (not conventional pip terminology).
# Example: most 5-digit FX quotes use 0.00001, so 300 points = 0.00300.
BASE_TARGET_POINTS = 300
TARGET_POINT_SIZE = {
    "forex": 0.00001,
    "jpy": 0.001,
    "gold": 0.01,
    "silver": 0.001,
    "crypto": 0.1,
}






MIN_RR_TP1 = 0.80
MIN_RR_TP2 = 1.30
MIN_RR_TP3 = 1.90




CORRELATION_WINDOW_DAYS = 30
CORRELATION_THRESHOLD = 0.70








LOGO_CANDIDATES = ["file_000000005cb4824697f509df31f2168a.png",
                    "logo.png", "assets/logo.png", "static/logo.png"]




ASSET_PROFILES = {
    "forex": {"swing_order": 3, "structure_lookback": 120},
    "gold": {"swing_order": 3, "structure_lookback": 175},
    "crypto": {"swing_order": 4, "structure_lookback": 250},
}




PAIRS = {
    "XAU/USD (Gold)": "GC=F", "XAG/USD (Silver)": "SI=F",
"EUR/USD": "EURUSD=X",
    "GBP/USD": "GBPUSD=X", "USD/JPY": "USDJPY=X", "USD/CHF": "USDCHF=X",
    "AUD/USD": "AUDUSD=X", "NZD/USD": "NZDUSD=X", "USD/CAD": "USDCAD=X",
    "EUR/GBP": "EURGBP=X", "EUR/JPY": "EURJPY=X", "EUR/CHF": "EURCHF=X",
    "EUR/AUD": "EURAUD=X", "EUR/NZD": "EURNZD=X", "EUR/CAD": "EURCAD=X",
    "GBP/JPY": "GBPJPY=X", "GBP/CHF": "GBPCHF=X", "GBP/AUD": "GBPAUD=X",
    "GBP/NZD": "GBPNZD=X", "GBP/CAD": "GBPCAD=X", "AUD/JPY": "AUDJPY=X",
    "AUD/CHF": "AUDCHF=X", "AUD/NZD": "AUDNZD=X", "AUD/CAD": "AUDCAD=X",
    "NZD/JPY": "NZDJPY=X", "NZD/CHF": "NZDCHF=X", "NZD/CAD": "NZDCAD=X",
    "CAD/JPY": "CADJPY=X", "CAD/CHF": "CADCHF=X",
    "BTC/USD (Bitcoin)": "BTC-USD", "ETH/USD (Ethereum)": "ETH-USD"}




YF_SYMBOL_ALTERNATIVES = {
    "GC=F": ["GC=F", "XAUUSD=X", "GLD"], "SI=F": ["SI=F", "XAGUSD=X", "SLV"],
    "BTC-USD": ["BTC-USD", "BTC=F"], "ETH-USD": ["ETH-USD", "ETH=F"],
    "EURUSD=X": ["EURUSD=X", "EUR=F"], "GBPUSD=X": ["GBPUSD=X", "GBP=F"],
    "USDJPY=X": ["USDJPY=X", "JPY=F"], "AUDUSD=X": ["AUDUSD=X", "AUD=F"],
    "USDCAD=X": ["USDCAD=X", "CAD=F"], "USDCHF=X": ["USDCHF=X", "CHF=F"],
    "NZDUSD=X": ["NZDUSD=X", "NZD=F"],}




CENTRAL_BANK_RATES = {"USD": 5.25, "EUR": 4.00, "GBP": 5.25, "JPY": 0.10,
                       "CHF": 1.75, "AUD": 4.35, "NZD": 5.50, "CAD": 4.75}




CURRENCY_PAIRS_MAP = {
    "USD": [("EURUSD=X", -1), ("GBPUSD=X", -1), ("AUDUSD=X", -1),
            ("NZDUSD=X", -1), ("USDJPY=X", 1), ("USDCHF=X", 1), ("USDCAD=X", 1)],
    "EUR": [("EURUSD=X", 1), ("EURGBP=X", 1), ("EURJPY=X", 1),
            ("EURCHF=X", 1), ("EURAUD=X", 1), ("EURNZD=X", 1), ("EURCAD=X", 1)],
    "GBP": [("GBPUSD=X", 1), ("EURGBP=X", -1), ("GBPJPY=X", 1),
            ("GBPCHF=X", 1), ("GBPAUD=X", 1), ("GBPNZD=X", 1), ("GBPCAD=X", 1)],
    "JPY": [("USDJPY=X", -1), ("EURJPY=X", -1), ("GBPJPY=X", -1),
            ("AUDJPY=X", -1), ("NZDJPY=X", -1), ("CADJPY=X", -1)],
    "CHF": [("USDCHF=X", -1), ("EURCHF=X", -1), ("GBPCHF=X", -1),
            ("AUDCHF=X", -1), ("NZDCHF=X", -1), ("CADCHF=X", -1)],
    "AUD": [("AUDUSD=X", 1), ("EURAUD=X", -1), ("GBPAUD=X", -1),
            ("AUDJPY=X", 1), ("AUDCHF=X", 1), ("AUDNZD=X", 1), ("AUDCAD=X", 1)],
    "NZD": [("NZDUSD=X", 1), ("EURNZD=X", -1), ("GBPNZD=X", -1),
            ("NZDJPY=X", 1), ("NZDCHF=X", 1), ("AUDNZD=X", -1), ("NZDCAD=X", 1)],
    "CAD": [("USDCAD=X", -1), ("EURCAD=X", -1), ("GBPCAD=X", -1),
            ("AUDCAD=X", -1), ("NZDCAD=X", -1), ("CADJPY=X", 1), ("CADCHF=X", 1)]}








def get_secret(name, default=""):
    try:
        if name in st.session_state:
            v = st.session_state[name]
            if v is not None:
                return str(v)
    except Exception: pass
    try:
        v = st.secrets.get(name, None)
        if v is not None: return str(v)
    except Exception: pass
    return os.getenv(name, default)








def init_state():
    defaults = {
        "selected_pair": "XAU/USD (Gold)", "all_signals": None,
        "economic_events": None, "analyzing_all": False, "analysis_time": None,
        "backtest_results": None, "strict_filters": False,
        "show_calendar_today": False, "show_session_info": False,
        "show_market_status": False, "trade_journal": [],
        "ml_model": None, "_ccy_strength_cache": {},
        "show_details": False,
        "strong_trade_result": None,
        "selected_pair_analysis": None,
        "selected_pair_analysis_name": None,
        "key_test_results": None,
        "key_test_time": None}
    for k, v in defaults.items():
        if k not in st.session_state: st.session_state[k] = v




init_state()










def assess_data_freshness(index_value, now=None, max_age_hours=8.0):
    """Assess 4H analysis-bar age conservatively; timestamps may mark bar opens."""
    now = now or datetime.now(timezone.utc)
    try:
        ts = pd.Timestamp(index_value)
        if ts.tzinfo is None:
            ts = ts.tz_localize(timezone.utc)
        else:
            ts = ts.tz_convert(timezone.utc)
        age = max(0.0, (now - ts.to_pydatetime()).total_seconds() / 3600.0)
        status = "STALE" if age > float(max_age_hours) else "FRESH_OR_CURRENT_4H_BAR"
        return {"status": status, "age_hours": round(age, 2),
                "max_age_hours": float(max_age_hours), "timestamp_utc": ts.strftime("%Y-%m-%d %H:%M UTC")}
    except Exception:
        return {"status": "UNKNOWN", "age_hours": None,
                "max_age_hours": float(max_age_hours), "timestamp_utc": str(index_value)}


def safe_float(v, default=np.nan):
    try:
        x = float(v)
        return x if np.isfinite(x) else default
    except Exception: return default




def clamp(v, lo, hi): return max(lo, min(hi, v))




def safe_bool(v):
    try: return bool(v) and not pd.isna(v)
    except Exception: return False




def asset_type_from_name(name):
    n = str(name).lower()
    if any(x in n for x in ["gold", "silver", "xau", "xag"]): return "gold"
    if any(x in n for x in ["bitcoin", "ethereum", "btc", "eth"]): return "crypto"
    return "forex"




def profile_for(name): return ASSET_PROFILES[asset_type_from_name(name)]








def fmt_price(v, pair_name):
    if v is None or not np.isfinite(safe_float(v)): return "N/A"
    if asset_type_from_name(pair_name) in ("gold","crypto"):
        return f"${float(v):,.2f}"
    return f"{float(v):.5f}"








def img_to_base64(path):
    try:
        with open(path,"rb") as f: return base64.b64encode(f.read()).decode()
    except Exception: return None




def load_logo_b64():
    for p in LOGO_CANDIDATES:
        if Path(p).exists():
            b64 = img_to_base64(p)
            if b64: return b64
    return None




def parse_pair_currencies(pair_name):
    name = str(pair_name).upper()
    if "/" not in name: return "", ""
    parts = name.split("/")
    base = parts[0].strip().split()[0].split("(")[0]
    quote = parts[1].strip().split()[0].split("(")[0] if len(parts) > 1 else ""
    return base, quote




































def sanitize_yf_symbol(sym):
    s = str(sym).strip().replace("(","").replace(")","")
    if "/" in s and s.count("/") == 1:
        a, b = s.split("/")
        a, b = a.strip(), b.strip()
        if a.upper() in ("BTC","ETH","SOL","XRP","ADA"): return f"{a.upper()}-{b.upper()}"
        return f"{a.upper()}{b.upper()}=X"
    return s




def normalize_ohlcv(df, min_rows=50):
    if df is None or df.empty: return None
    df = df.copy()
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = [c[0] if isinstance(c, tuple) else c for c in df.columns]
    rename = {}
    for c in df.columns:
        lc = str(c).lower()
        if lc == "open": rename[c] = "open"
        elif lc == "high": rename[c] = "high"
        elif lc == "low": rename[c] = "low"
        elif lc == "close": rename[c] = "close"
        elif lc in ("volume","vol"): rename[c] = "volume"
    df = df.rename(columns=rename)
    req = ["open","high","low","close"]
    if any(c not in df.columns for c in req): return None
    if "volume" not in df.columns: df["volume"] = 0.0
    for c in req + ["volume"]: df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df[req + ["volume"]].dropna(subset=req)
    df = df[~df.index.duplicated(keep="last")].sort_index()
    return df if len(df) >= min_rows else None




@st.cache_data(ttl=60, show_spinner=False)
def get_yfinance(symbol, period="3mo", interval="4h"):
    try:
        return normalize_ohlcv(yf.download(sanitize_yf_symbol(symbol),
            period=period, interval=interval, auto_adjust=False,
            progress=False, threads=False))
    except Exception: return None




@st.cache_data(ttl=120, show_spinner=False)
def get_twelve_data(symbol, interval="4h", outputsize=500):
    api_key = get_secret("TWELVE_API_KEY")
    if not api_key: return None
    mp = {"GC=F":"XAU/USD","SI=F":"XAG/USD","EURUSD=X":"EUR/USD",
          "GBPUSD=X":"GBP/USD","USDJPY=X":"USD/JPY","USDCHF=X":"USD/CHF",
          "AUDUSD=X":"AUD/USD","NZDUSD=X":"NZD/USD","USDCAD=X":"USD/CAD",
          "BTC-USD":"BTC/USD","ETH-USD":"ETH/USD"}
    td = mp.get(symbol, sanitize_yf_symbol(symbol))
    im = {"5m":"5min","15m":"15min","1h":"1h","4h":"4h","1d":"1day"}
    try:
        r = requests.get("https://api.twelvedata.com/time_series",
            params={"symbol": td, "interval": im.get(interval, interval),
                    "outputsize": outputsize, "apikey": api_key,
                    "format":"JSON"}, timeout=10)
        data = r.json()
        if "values" not in data: return None
        df = pd.DataFrame(data["values"])
        df["datetime"] = pd.to_datetime(df["datetime"])
        df = df.set_index("datetime").sort_index()
        return normalize_ohlcv(df)
    except Exception: return None




@st.cache_data(ttl=90, show_spinner=False)
def get_historical_data(symbol, period="3mo", interval="4h"):
    for s in YF_SYMBOL_ALTERNATIVES.get(symbol, [symbol]):
        df = get_yfinance(s, period, interval)
        if df is not None and len(df) >= 50: return df
    df = get_yfinance(sanitize_yf_symbol(symbol), period, interval)
    if df is not None and len(df) >= 50: return df
    df = get_twelve_data(symbol, interval, 500)
    if df is not None and len(df) >= 50: return df
    for s in YF_SYMBOL_ALTERNATIVES.get(symbol, [symbol]):
        df = get_yfinance(s, "1mo", interval)
        if df is not None and len(df) >= 30: return df
    return None




@st.cache_data(ttl=30, show_spinner=False)
def get_spot_price(symbol):
    for s in YF_SYMBOL_ALTERNATIVES.get(symbol, [symbol]):
        for p, i in [("5d","1h"),("1mo","1d")]:
            try:
                df = normalize_ohlcv(yf.download(sanitize_yf_symbol(s), period=p,
                    interval=i, auto_adjust=False, progress=False, threads=False),
                    min_rows=2)
                if df is not None and len(df) >= 2:
                    pc = float(df["close"].iloc[-2]); lt = float(df["close"].iloc[-1])
                    return lt, ((lt - pc) / pc * 100) if pc else 0.0
            except Exception: continue
    try:
        df = get_twelve_data(symbol, "1h", 5)
        if df is not None and len(df) >= 2:
            pc = float(df["close"].iloc[-2]); lt = float(df["close"].iloc[-1])
            return lt, ((lt - pc) / pc * 100) if pc else 0.0
    except Exception: pass
    try:
        df = get_historical_data(symbol, "3mo", "4h")
        if df is not None and not df.empty: return float(df["close"].iloc[-1]), 0.0
    except Exception: pass
    return None, None








@st.cache_data(ttl=600, show_spinner=False)
def get_currency_strength_matrix():
    strength = {}
    for ccy, pairs in CURRENCY_PAIRS_MAP.items():
        ch = []
        for sym, sign in pairs:
            try:
                df = get_historical_data(sym, "1mo", "1d")
                if df is None or len(df) < 21: continue
                pct = (df["close"].iloc[-1] - df["close"].iloc[-21]) / df["close"].iloc[-21] * 100
                if np.isfinite(pct): ch.append(sign * pct)
            except Exception: continue
        if ch:
            strength[ccy] = float(np.mean(ch))
    if not strength: return {}
    ma = max(abs(v) for v in strength.values()) or 1.0
    return {k: (v / ma) * 100 for k, v in strength.items()}




def get_interest_rate_differential(pair_name):
    b, q = parse_pair_currencies(pair_name)
    if not b or not q: return 0.0, "لا يوجد زوج صالح"
    if b not in CENTRAL_BANK_RATES or q not in CENTRAL_BANK_RATES:
        return 0.0, f"معدلات غير متاحة ({b}/{q})"
    d = CENTRAL_BANK_RATES[b] - CENTRAL_BANK_RATES[q]
    return d, f"{b}: {CENTRAL_BANK_RATES[b]}% | {q}: {CENTRAL_BANK_RATES[q]}% | Diff: {d:+.2f}%"




@st.cache_data(ttl=600, show_spinner=False)
def get_bond_yields():
    r = {"us10y": None, "us5y": None, "us30y": None, "us10y_change": 0.0,
         "us10y_trend": "NEUTRAL", "curve_10y_5y": None, "curve_state": "UNKNOWN",
         "gold_yield_corr": None, "yield_vs_dollar": "NEUTRAL"}
    try:
        tnx = get_historical_data("^TNX", "3mo", "1d")
        if tnx is not None and len(tnx) >= 20:
            yn = float(tnx["close"].iloc[-1]); y5 = float(tnx["close"].iloc[-5])
            y20 = float(tnx["close"].iloc[-20])
            r["us10y"] = yn; r["us10y_change"] = yn - y5
            if yn > y20 + 0.15: r["us10y_trend"] = "RISING"
            elif yn < y20 - 0.15: r["us10y_trend"] = "FALLING"
            else: r["us10y_trend"] = "STABLE"
        fvx = get_historical_data("^FVX", "3mo", "1d")
        if fvx is not None and len(fvx) >= 5:
            r["us5y"] = float(fvx["close"].iloc[-1])
        tyx = get_historical_data("^TYX", "3mo", "1d")
        if tyx is not None and len(tyx) >= 5:
            r["us30y"] = float(tyx["close"].iloc[-1])
        if r["us10y"] and r["us5y"]:
            c = r["us10y"] - r["us5y"]; r["curve_10y_5y"] = c
            if c > 0.10: r["curve_state"] = "STEEP"
            elif c < -0.10: r["curve_state"] = "INVERTED"
            else: r["curve_state"] = "FLAT"
        gold = get_historical_data("GC=F", "3mo", "1d")
        if tnx is not None and gold is not None:
            al = pd.concat([tnx["close"].pct_change(), gold["close"].pct_change()],
                          axis=1, join="inner").dropna()
            if len(al) >= 30:
                c = float(al.iloc[-30:, 0].corr(al.iloc[-30:, 1]))
                if np.isfinite(c): r["gold_yield_corr"] = c
        if r["us10y_trend"] == "RISING": r["yield_vs_dollar"] = "BULLISH_USD"
        elif r["us10y_trend"] == "FALLING": r["yield_vs_dollar"] = "BEARISH_USD"
    except Exception: pass
    return r




def get_bond_bias_for_pair(pair_name, bonds=None):
    if bonds is None: bonds = get_bond_yields()
    b, q = parse_pair_currencies(pair_name)
    if not b or not q: return 0.0, 0.0, ""
    ub = 0.0; ube = 0.0; rr = []
    if bonds["us10y_trend"] == "RISING": ub += 20; rr.append("US10Y↑")
    elif bonds["us10y_trend"] == "FALLING": ube += 20; rr.append("US10Y↓")
    gyc = bonds.get("gold_yield_corr")
    if gyc is not None and ("GOLD" in pair_name.upper() or "XAU" in pair_name.upper()):
        if gyc < -0.30 and bonds["us10y_trend"] == "FALLING": ube += 15
        elif gyc < -0.30 and bonds["us10y_trend"] == "RISING": ub += 15
    if b == "USD": return ub, ube, " · ".join(rr)
    elif q == "USD": return ube, ub, " · ".join(rr)
    return 0.0, 0.0, " · ".join(rr)
























































def calculate_smc_range(df, period=14):
    """Rolling median candle true-range used only to normalize SMC displacement."""
    previous = df["close"].shift(1)
    true_range = pd.concat([df["high"]-df["low"], (df["high"]-previous).abs(),
                            (df["low"]-previous).abs()], axis=1).max(axis=1)
    return true_range.rolling(period, min_periods=max(3, period//2)).median()


def find_confirmed_swings(df, order=3):
    out = df.copy(); w = 2*order+1
    if len(out) < w:
        out["swing_high"] = False; out["swing_low"] = False
        out["swing_high_price"] = np.nan; out["swing_low_price"] = np.nan
        return out
    rm = out["high"].rolling(w, min_periods=w).max()
    rn = out["low"].rolling(w, min_periods=w).min()
    im = (out["high"] >= rm - 1e-12) & rm.notna()
    inn = (out["low"] <= rn + 1e-12) & rn.notna()
    out["swing_high"] = im.shift(order).fillna(False).astype(bool)
    out["swing_low"] = inn.shift(order).fillna(False).astype(bool)
    out["swing_high_price"] = out["high"].shift(order).where(out["swing_high"], np.nan)
    out["swing_low_price"] = out["low"].shift(order).where(out["swing_low"], np.nan)
    return out
























def detect_bos_mss(df):
    out = df.copy(); n = len(out)
    bbu = np.zeros(n, dtype=bool); bbe = np.zeros(n, dtype=bool)
    mbu = np.zeros(n, dtype=bool); mbe = np.zeros(n, dtype=bool)
    if n == 0:
        out["bos_bullish"] = bbu; out["bos_bearish"] = bbe
        out["mss_bullish"] = mbu; out["mss_bearish"] = mbe; return out
    sh = out["swing_high"].values; sl = out["swing_low"].values
    if "swing_high_price" in out.columns:
        shp = out["swing_high_price"].values
        slp = out["swing_low_price"].values
    else:
        shp = out["high"].values
        slp = out["low"].values
    ca = out["close"].values
    st = "RANGE"; lh = np.nan; ll = np.nan
    for i in range(n):
        if i > 0:
            if sh[i-1] and np.isfinite(shp[i-1]): lh = shp[i-1]
            if sl[i-1] and np.isfinite(slp[i-1]): ll = slp[i-1]
        if i < 10: continue
        c = ca[i]
        if np.isfinite(lh) and c > lh:
            bbu[i] = True
            if st == "BEARISH": mbu[i] = True
            st = "BULLISH"; lh = np.nan
        elif np.isfinite(ll) and c < ll:
            bbe[i] = True
            if st == "BULLISH": mbe[i] = True
            st = "BEARISH"; ll = np.nan
    out["bos_bullish"] = bbu; out["bos_bearish"] = bbe
    out["mss_bullish"] = mbu; out["mss_bearish"] = mbe
    return out








def detect_liquidity_sweeps(df, tol_range=0.10):
    out = df.copy(); t = out["smc_range"] * tol_range
    ph = out["high"].rolling(3).max().shift(1)
    pl = out["low"].rolling(3).min().shift(1)
    out["liquidity_sweep_bearish"] = ((out["high"] > ph + t) & (out["close"] < ph)).fillna(False)
    out["liquidity_sweep_bullish"] = ((out["low"] < pl - t) & (out["close"] > pl)).fillna(False)
    return out




def detect_fvg(df):
    out = df.copy()
    bf = (out["low"] > out["high"].shift(2)).fillna(False)
    be = (out["high"] < out["low"].shift(2)).fillna(False)
    out["fvg_bullish"] = bf; out["fvg_bearish"] = be
    out["fvg_bull_low"] = out["high"].shift(2).where(bf, np.nan)
    out["fvg_bull_high"] = out["low"].where(bf, np.nan)
    out["fvg_bear_low"] = out["high"].where(be, np.nan)
    out["fvg_bear_high"] = out["low"].shift(2).where(be, np.nan)
    return out




def detect_order_blocks(df):
    out = df.copy()
    body = (out["close"] - out["open"]).abs()
    strong = body >= 1.20 * out["smc_range"]
    po = out["open"].shift(1); pc = out["close"].shift(1)
    ph = out["high"].shift(1); pl = out["low"].shift(1)
    bbo = (strong & (pc < po) & (out["close"] > ph)).fillna(False)
    beo = (strong & (pc > po) & (out["close"] < pl)).fillna(False)
    out["order_block_bullish"] = bbo; out["order_block_bearish"] = beo
    valid = bbo | beo
    out["ob_low"] = pl.where(valid, np.nan)
    out["ob_high"] = ph.where(valid, np.nan)
    return out




def add_premium_discount(df, lb=50):
    out = df.copy()
    sh = out["high"].rolling(lb).max().shift(1)
    sl = out["low"].rolling(lb).min().shift(1)
    m = (sh + sl) / 2
    out["range_high"] = sh; out["range_low"] = sl; out["premium_mid"] = m
    out["in_discount"] = out["close"] < m; out["in_premium"] = out["close"] > m
    return out




def analyze_smc(df, profile):
    out = df.copy()
    out = find_confirmed_swings(out, profile["swing_order"])
    out = detect_bos_mss(out)
    out = detect_liquidity_sweeps(out)
    out = detect_fvg(out)
    out = detect_order_blocks(out)
    out = add_premium_discount(out, min(profile["structure_lookback"], 100))
    hi = out.index[out["swing_high"]]; lo = out.index[out["swing_low"]]
    out["bsl"] = np.nan; out["ssl"] = np.nan
    if len(hi):
        v = safe_float(out.loc[hi[-1], "swing_high_price"],
                        safe_float(out.loc[hi[-1], "high"]))
        if np.isfinite(v): out["bsl"] = v
    if len(lo):
        v = safe_float(out.loc[lo[-1], "swing_low_price"],
                        safe_float(out.loc[lo[-1], "low"]))
        if np.isfinite(v): out["ssl"] = v
    return out


































def prepare_smc_features(df, pair_name):
    """Prepare OHLC structure, liquidity, FVG and OB only. No classical indicators."""
    if df is None or len(df) < 20:
        return None
    out = df.copy()
    out.columns = [str(c).lower() for c in out.columns]
    required = {"open", "high", "low", "close"}
    if not required.issubset(out.columns):
        return None
    for col in required:
        out[col] = pd.to_numeric(out[col], errors="coerce")
    out = out.dropna(subset=list(required))
    if len(out) < 20:
        return None
    profile = profile_for(pair_name)
    out["smc_range"] = calculate_smc_range(out, 14)
    out = analyze_smc(out, profile)
    return out





def timeframe_bias(df, pair_name=None):
    """Directional bias from confirmed market structure only."""
    x = prepare_smc_features(df, pair_name or "")
    if x is None or len(x) < 20:
        return "NEUTRAL", 0
    recent = x.tail(30)
    last = recent.iloc[-1]
    if safe_bool(last.get("bos_bullish")) or safe_bool(last.get("mss_bullish")):
        return "BULLISH", 9 if safe_bool(last.get("mss_bullish")) else 8
    if safe_bool(last.get("bos_bearish")) or safe_bool(last.get("mss_bearish")):
        return "BEARISH", 9 if safe_bool(last.get("mss_bearish")) else 8
    highs = recent.loc[recent.get("swing_high", False).fillna(False), "swing_high_price"].dropna() if "swing_high" in recent else pd.Series(dtype=float)
    lows = recent.loc[recent.get("swing_low", False).fillna(False), "swing_low_price"].dropna() if "swing_low" in recent else pd.Series(dtype=float)
    if len(highs) >= 2 and len(lows) >= 2:
        hh = highs.iloc[-1] > highs.iloc[-2]
        hl = lows.iloc[-1] > lows.iloc[-2]
        lh = highs.iloc[-1] < highs.iloc[-2]
        ll = lows.iloc[-1] < lows.iloc[-2]
        if hh and hl: return "BULLISH", 7
        if lh and ll: return "BEARISH", 7
    return "NEUTRAL", 0


def calculate_volume_profile(df, bins=48, value_area=0.70):
    """Approximate volume-at-price profile using candle typical price and reported volume.
    Forex feeds commonly expose tick_volume; the returned source states which field was used.
    """
    empty = {"available": False, "source": "Unavailable", "poc": None,
             "vah": None, "val": None, "total_volume": 0.0, "bins": []}
    if df is None or len(df) < 30:
        return empty
    work = df.tail(1200).copy()
    vol_col = next((c for c in ("volume", "tick_volume", "Volume") if c in work.columns), None)
    if vol_col is None:
        return {**empty, "source": "No volume/tick_volume field"}
    try:
        vol = pd.to_numeric(work[vol_col], errors="coerce").fillna(0).clip(lower=0)
        typical = (pd.to_numeric(work["high"], errors="coerce") +
                   pd.to_numeric(work["low"], errors="coerce") +
                   pd.to_numeric(work["close"], errors="coerce")) / 3.0
        valid = typical.notna() & vol.gt(0)
        typical, vol = typical[valid], vol[valid]
        if len(typical) < 20 or float(vol.sum()) <= 0:
            return {**empty, "source": f"{vol_col}: insufficient usable volume"}
        hist, edges = np.histogram(typical.to_numpy(), bins=max(12, int(bins)),
                                   range=(float(typical.min()), float(typical.max())),
                                   weights=vol.to_numpy())
        if not len(hist) or float(hist.sum()) <= 0:
            return {**empty, "source": f"{vol_col}: empty profile"}
        centers = (edges[:-1] + edges[1:]) / 2.0
        poc_i = int(np.argmax(hist)); included = {poc_i}; acc = float(hist[poc_i])
        target = float(hist.sum()) * float(value_area)
        left = right = poc_i
        while acc < target and (left > 0 or right < len(hist)-1):
            lv = hist[left-1] if left > 0 else -1
            rv = hist[right+1] if right < len(hist)-1 else -1
            if rv > lv:
                right += 1; acc += float(hist[right]); included.add(right)
            else:
                left -= 1; acc += float(hist[left]); included.add(left)
        return {"available": True, "source": "Tick Volume (proxy)" if vol_col.lower()=="tick_volume" else "Reported Volume",
                "volume_field": vol_col, "poc": float(centers[poc_i]),
                "vah": float(edges[max(included)+1]), "val": float(edges[min(included)]),
                "total_volume": float(hist.sum()),
                "bins": [{"price": float(centers[i]), "volume": float(hist[i])} for i in range(len(hist))]}
    except Exception as exc:
        return {**empty, "source": f"Profile calculation error: {type(exc).__name__}"}


def evaluate_volume_profile_confluence(profile, direction, price):
    """Check whether the current price is interacting with a meaningful value-area level."""
    if not profile or not profile.get("available") or direction not in ("BUY", "SELL"):
        return False, "Volume Profile غير متاح أو بيانات الحجم غير كافية"
    poc, vah, val = (safe_float(profile.get(k), np.nan) for k in ("poc", "vah", "val"))
    price = safe_float(price, np.nan)
    if not all(np.isfinite(x) for x in (poc, vah, val, price)):
        return False, "مستويات Volume Profile غير صالحة"
    tolerance = abs(price) * 0.00015
    if direction == "BUY":
        near = min(abs(price-poc), abs(price-val)) <= tolerance
        accepted = price >= val and (near or price > poc)
        msg = f"BUY VP: POC={poc:.5f}, VAL={val:.5f}, VAH={vah:.5f} — {'متوافق' if accepted else 'بعيد/غير مؤكد'}"
    else:
        near = min(abs(price-poc), abs(price-vah)) <= tolerance
        accepted = price <= vah and (near or price < poc)
        msg = f"SELL VP: POC={poc:.5f}, VAL={val:.5f}, VAH={vah:.5f} — {'متوافق' if accepted else 'بعيد/غير مؤكد'}"
    return bool(accepted), msg



def get_timeframe_data_with_source(symbol, period, interval):
    """Fetch a timeframe dataset and report the real provider used."""
    for candidate in YF_SYMBOL_ALTERNATIVES.get(symbol, [symbol]):
        frame = get_yfinance(candidate, period, interval)
        if frame is not None and len(frame) >= 30:
            return frame, f"Yahoo Finance ({candidate})"
    candidate = sanitize_yf_symbol(symbol)
    frame = get_yfinance(candidate, period, interval)
    if frame is not None and len(frame) >= 30:
        return frame, f"Yahoo Finance ({candidate})"
    frame = get_twelve_data(symbol, interval, 500)
    if frame is not None and len(frame) >= 30:
        return frame, "Twelve Data"
    return None, "Unavailable"


@st.cache_data(ttl=120, show_spinner=False)
def get_mtf_analysis(symbol, pair_name=None):
    """H4/H1/M15/M5 structure roles only; no indicator-derived votes."""
    frames = {"H4": ("6mo", "4h"), "H1": ("3mo", "1h"),
              "M15": ("30d", "15m"), "M5": ("5d", "5m")}
    details = {}
    for tf, (period, interval) in frames.items():
        frame, source = get_timeframe_data_with_source(symbol, period, interval)
        bias, strength = timeframe_bias(frame, pair_name)
        x = prepare_smc_features(frame, pair_name or "") if frame is not None else None
        structure = "غير متاح"; bos_mss = "—"
        if x is not None and len(x):
            last = x.iloc[-1]
            structure = bias
            if safe_bool(last.get("mss_bullish")): bos_mss = "CHoCH صاعد"
            elif safe_bool(last.get("mss_bearish")): bos_mss = "CHoCH هابط"
            elif safe_bool(last.get("bos_bullish")): bos_mss = "BOS صاعد"
            elif safe_bool(last.get("bos_bearish")): bos_mss = "BOS هابط"
            else: bos_mss = "لا يوجد كسر حديث"
        details[tf] = {"bias": bias, "strength": strength, "source": source,
                       "data_time": str(frame.index[-1]) if frame is not None and len(frame) else "—",
                       "structure": structure, "bos_mss": bos_mss,
                       "available": bool(x is not None and len(x) >= 20)}
    higher = [details[k]["bias"] for k in ("H4", "H1") if details[k]["available"]]
    if higher.count("BULLISH") > higher.count("BEARISH") and higher.count("BULLISH"):
        overall = "BULLISH"
    elif higher.count("BEARISH") > higher.count("BULLISH") and higher.count("BEARISH"):
        overall = "BEARISH"
    else:
        overall = "NEUTRAL"
    details["consensus"] = {"bullish": higher.count("BULLISH"), "bearish": higher.count("BEARISH"),
                            "label": overall, "frames_checked": len(higher)}
    return overall, 70.0 if overall != "NEUTRAL" else 50.0, details
























HTF_OPPOSING_LEVEL_BUFFER_ATR = 0.45





















































PILLAR_WEIGHTS = {"structure": 0.28, "trend": 0.18, "momentum": 0.14,
                  "volume": 0.14, "context": 0.26}





def smc_setup_engine(df, lookback=40):
    """Sequential SMC validation: sweep -> displacement -> FVG -> mitigation -> rejection."""
    result = {"direction":"NEUTRAL", "state":"NO_SETUP", "label":"لا يوجد نموذج مكتمل",
              "sweep":False, "displacement":False, "fvg":False, "mitigation":False,
              "rejection":False, "zone_low":None, "zone_high":None, "target":None,
              "invalid_reason":None, "details":[]}
    if df is None or len(df) < 12:
        result.update(state="INSUFFICIENT_DATA", label="بيانات غير كافية"); return result
    w = df.tail(max(lookback, 12)).copy().reset_index(drop=True)
    last = w.iloc[-1]
    smc_range = safe_float(last.get("smc_range"), 0.0)
    if not smc_range or smc_range <= 0:
        result.update(state="INSUFFICIENT_DATA", label="نطاق الشموع غير كافٍ لتأكيد displacement"); return result
    events=[]
    for i, row in w.iterrows():
        if safe_bool(row.get("liquidity_sweep_bullish")): events.append((i,"BUY"))
        if safe_bool(row.get("liquidity_sweep_bearish")): events.append((i,"SELL"))
    if not events:
        result.update(state="WAITING_FOR_SWEEP", label="انتظار سحب السيولة"); return result
    sweep_i, direction = events[-1]
    result["direction"] = direction
    result["sweep"] = True
    # Displacement must occur AFTER the selected directional sweep.
    disp_i = None
    for i in range(sweep_i+1, len(w)):
        row=w.iloc[i]; a=safe_float(row.get("smc_range"),0)
        body=safe_float(row.get("close"),0)-safe_float(row.get("open"),0)
        if a>0 and ((direction=="BUY" and body>=1.2*a) or (direction=="SELL" and body<=-1.2*a)):
            disp_i=i; break
    result["displacement"] = disp_i is not None
    if disp_i is None:
        result.update(state="WAITING_FOR_DISPLACEMENT", label="Sweep مرصود — انتظار Displacement لاحق")
        return result
    # Only accept a directional FVG formed after that displacement.
    lo_col,hi_col,flag = (("fvg_bull_low","fvg_bull_high","fvg_bullish") if direction=="BUY"
                          else ("fvg_bear_low","fvg_bear_high","fvg_bearish"))
    fvg_i=None; zlo=zhi=None
    for i in range(disp_i+1,len(w)):
        row=w.iloc[i]
        if safe_bool(row.get(flag)):
            lo=safe_float(row.get(lo_col),np.nan); hi=safe_float(row.get(hi_col),np.nan)
            if np.isfinite(lo) and np.isfinite(hi) and hi>lo:
                fvg_i=i; zlo,zhi=lo,hi; break
    result["fvg"] = fvg_i is not None
    if fvg_i is None:
        result.update(state="WAITING_FOR_FVG", label="Displacement مؤكد — انتظار FVG لاحق")
        return result
    result["zone_low"],result["zone_high"]=zlo,zhi
    # Mitigation must occur after the FVG exists; confirmation is evaluated on the latest closed bar.
    post=w.iloc[fvg_i+1:]
    if len(post):
        touched=((post["low"]<=zhi)&(post["high"]>=zlo)).any()
        result["mitigation"] = bool(touched)
    if not result["mitigation"]:
        result.update(state="WAITING_FOR_RETRACEMENT", label="انتظار عودة السعر إلى FVG بعد تكوّنه")
        return result
    cur=last; close=safe_float(cur.get("close"),0); op=safe_float(cur.get("open"),0)
    result["rejection"] = bool((direction=="BUY" and close>op and close>zlo) or
                                (direction=="SELL" and close<op and close<zhi))
    if not result["rejection"]:
        result.update(state="WAITING_FOR_CONFIRMATION", label="تمت ملامسة FVG — انتظار رفض سعري")
        return result
    target_col="swing_high_price" if direction=="BUY" else "swing_low_price"
    if target_col in w.columns:
        vals=w[target_col].dropna()
        result["target"]=safe_float(vals.iloc[-1],None) if len(vals) else None
    result.update(state="ENTRY_CONFIRMED", label="تسلسل SMC مكتمل — راجع موقع الدخول وفلتر التنفيذ")
    result["details"]=[f"Sweep عند الشمعة {sweep_i}",f"Displacement بعده عند {disp_i}",
                       f"FVG بعد Displacement عند {fvg_i}","Mitigation لاحق مؤكد","رفض سعري على آخر شمعة"]
    return result













def get_fundamental_score(pair_name, ccy_strength=None, rate_diff=0.0, bonds=None):
    if ccy_strength is None: ccy_strength = get_currency_strength_matrix()
    if bonds is None: bonds = get_bond_yields()
    base, quote = parse_pair_currencies(pair_name)
    buy = sell = 0.0; details = []
    if ccy_strength and base in ccy_strength and quote in ccy_strength:
        base_strength = safe_float(ccy_strength.get(base), 0.0)
        quote_strength = safe_float(ccy_strength.get(quote), 0.0)
        diff = base_strength - quote_strength
        details.append({"factor":"Currency Strength", "base":base, "quote":quote,
                        "base_val":base_strength, "quote_val":quote_strength, "diff":diff})
        if diff >= 20: buy += 35
        elif diff >= 10: buy += 20
        elif diff <= -20: sell += 35
        elif diff <= -10: sell += 20
    if rate_diff is not None:
        diff = safe_float(rate_diff, 0.0)
        details.append({"factor":"Interest Rate Differential", "diff":diff})
        if diff >= 2: buy += 18
        elif diff >= 1: buy += 10
        elif diff <= -2: sell += 18
        elif diff <= -1: sell += 10
    if bonds:
        b_buy, b_sell, message = get_bond_bias_for_pair(pair_name, bonds)
        if b_buy or b_sell:
            buy += b_buy; sell += b_sell
            details.append({"factor":"Bond Yields", "buy":b_buy, "sell":b_sell, "msg":message})
    return clamp(buy, 0, 100), clamp(sell, 0, 100), details


def target_point_size(pair_name, price=None):
    """Return one platform point for the instrument's quoted precision."""
    name = str(pair_name or "").upper()
    if "GOLD" in name or "XAU" in name:
        return TARGET_POINT_SIZE["gold"]
    if "SILVER" in name or "XAG" in name:
        return TARGET_POINT_SIZE["silver"]
    if any(x in name for x in ("BTC", "BITCOIN", "ETH", "ETHEREUM")):
        return TARGET_POINT_SIZE["crypto"]
    if "JPY" in name:
        return TARGET_POINT_SIZE["jpy"]
    return TARGET_POINT_SIZE["forex"]


def fixed_target_distance(pair_name, points=BASE_TARGET_POINTS, price=None):
    return float(points) * target_point_size(pair_name, price)


def calculate_school_structural_levels(df, direction, entry, smc_range=None, school="SMC_SEQUENCE", evidence=None, base_levels=None, pair_name="EUR/USD"):
    """SMC structural invalidation beyond the liquidity-sweep extreme; no risk engine."""
    if df is None or len(df) < 10 or direction not in ("BUY", "SELL"):
        return None
    is_buy = direction == "BUY"
    recent = df.tail(24)
    structural = safe_float(recent["low"].min() if is_buy else recent["high"].max(), np.nan)
    if not np.isfinite(structural): return None
    # Small quote-precision buffer outside the swept liquidity extreme.
    buffer = max(abs(entry) * 0.00002, target_point_size(pair_name) * 2)
    stop = structural - buffer if is_buy else structural + buffer
    distance = abs(entry - stop)
    if not np.isfinite(distance) or distance <= 0: return None
    sign = 1.0 if is_buy else -1.0
    target_distance = safe_float((base_levels or {}).get("fixed_target_distance"),
                                 fixed_target_distance("EUR/USD", BASE_TARGET_POINTS, entry))
    tp1 = entry + sign * target_distance
    tp2 = entry + sign * target_distance * 1.50
    tp3 = entry + sign * target_distance * 2.00
    return {"entry":entry, "stop_loss":stop, "target1":tp1, "target2":tp2, "target3":tp3,
            "target_points":BASE_TARGET_POINTS, "target_distance":target_distance,
            "sl_level_price":structural, "sl_method":"SMC_LIQUIDITY_SWEEP_INVALIDATION",
            "sources":{"sl":"Beyond liquidity sweep extreme", "tp1":f"{BASE_TARGET_POINTS} broker points",
                       "tp2":"1.5 × TP1 distance", "tp3":"2 × TP1 distance"}}


def independent_opportunity_engine(df, current_price, pair_name, symbol=None, mtf_details=None):
    """Only SMC + Volume Profile + Fundamental are allowed to form the selected-pair decision."""
    out = {"candidates": [], "primary": None, "volume_profile": {}, "fundamental": {},
           "diagnostics": {"schools_checked": ["SMC", "VOLUME_PROFILE", "FUNDAMENTAL"], "rejections": []}}
    price = safe_float(current_price, np.nan)
    smc_frame, smc_source = get_timeframe_data_with_source(symbol, "30d", "15m") if symbol else (df, "Selected OHLC source")
    xdf = prepare_smc_features(smc_frame if smc_frame is not None else df, pair_name)
    if xdf is None or not np.isfinite(price):
        out["diagnostics"]["rejections"].append("بيانات OHLC غير كافية لتحليل SMC")
        return out
    if not mtf_details and symbol:
        _, _, mtf_details = get_mtf_analysis(symbol, pair_name)
    mtf_details = mtf_details or {}

    # Fundamental context is displayed regardless of whether a technical entry is ready.
    try: ccy = get_currency_strength_matrix()
    except Exception: ccy = {}
    try: rate_diff, rate_msg = get_interest_rate_differential(pair_name)
    except Exception: rate_diff, rate_msg = None, "غير متاح"
    try: bonds = get_bond_yields()
    except Exception: bonds = {}
    try:
        _rate_for_score = None if "غير متاحة" in str(rate_msg) else rate_diff
        fbuy, fsell, fdetails = get_fundamental_score(
            pair_name, ccy_strength=ccy, rate_diff=_rate_for_score, bonds=bonds)
    except Exception:
        fbuy, fsell, fdetails = 0.0, 0.0, []
    fund_bias = "BULLISH" if fbuy > fsell + 5 else "BEARISH" if fsell > fbuy + 5 else "NEUTRAL"
    out["fundamental"] = {"buy":fbuy, "sell":fsell, "bias":fund_bias, "details":fdetails,
        "currency_strength":ccy, "rate_diff":rate_diff, "rate_details":rate_msg, "bond_yields":bonds}

    # VP is computed even when SMC has no entry yet, so its levels remain visible for review.
    vp_frame, vp_source = (smc_frame, smc_source) if smc_frame is not None else (None, "Unavailable")
    vp = calculate_volume_profile(vp_frame)
    if vp.get("available"): vp["data_source"] = vp_source
    out["volume_profile"] = vp

    smc = smc_setup_engine(xdf, lookback=60)
    out["smc_setup"] = smc
    out["smc_df"] = xdf
    out["smc_data_source"] = smc_source
    if smc.get("state") != "ENTRY_CONFIRMED":
        out["diagnostics"]["rejections"].append("SMC: " + str(smc.get("label", "النموذج غير مكتمل")))
        return out
    direction = smc.get("direction")

    vp_ok, vp_message = evaluate_volume_profile_confluence(vp, direction, price)
    out["volume_profile_message"] = vp_message
    if not vp_ok:
        out["diagnostics"]["rejections"].append("Volume Profile: " + vp_message)
        return out

    # H4/H1 establish context, M15 defines the setup, M5 confirms entry timing.
    wanted = "BULLISH" if direction == "BUY" else "BEARISH"
    for tf in ("H4", "H1", "M15", "M5"):
        item = mtf_details.get(tf, {})
        if not item.get("available"):
            out["diagnostics"]["rejections"].append(f"{tf}: بيانات الهيكل غير متاحة")
            return out
        bias = str(item.get("bias", "NEUTRAL")).upper()
        if bias not in (wanted, "NEUTRAL"):
            out["diagnostics"]["rejections"].append(f"{tf}: الهيكل عكس اتجاه SMC")
            return out
        if tf in ("M15", "M5") and bias != wanted:
            out["diagnostics"]["rejections"].append(f"{tf}: مطلوب تأكيد اتجاه الدخول")
            return out

    # Fundamental disagreement affects context/confidence, never acts as a news/risk veto.
    conf = 76.0 + (5.0 if fund_bias == wanted else 0.0) + min(8.0, abs(fbuy-fsell)*0.08)
    if fund_bias not in (wanted, "NEUTRAL"): conf -= 7.0
    conf = float(clamp(conf, 60, 92))
    base_levels = {"fixed_target_distance": fixed_target_distance(pair_name, BASE_TARGET_POINTS, price)}
    levels = calculate_school_structural_levels(
        xdf, direction, price, safe_float(xdf.iloc[-1].get("smc_range"), np.nan),
        "SMC_SEQUENCE", evidence=smc.get("details", []), base_levels=base_levels, pair_name=pair_name)
    if not levels:
        out["diagnostics"]["rejections"].append("تعذر استخراج وقف هيكلي من قاع/قمة سحب السيولة")
        return out
    candidate = {"school":"SMC + VOLUME PROFILE + FUNDAMENTAL", "direction":direction,
        "confidence":round(conf,1), "reason":"SMC sequence confirmed + Volume Profile aligned",
        "evidence":list(smc.get("details",[]))+[vp_message], "levels":levels,
        "entry":price, "stop_loss":levels["stop_loss"], "target1":levels["target1"],
        "target2":levels["target2"], "target3":levels["target3"],
        "target_points":BASE_TARGET_POINTS, "target_distance":fixed_target_distance(pair_name,BASE_TARGET_POINTS,price),
        "status":"SIGNAL_READY", "fundamental":out["fundamental"], "mtf_details":mtf_details}
    out["candidates"].append(candidate); out["primary"] = candidate
    return out


def test_api_and_data_sources():
    """اختبار اتصال فعلي بالمصادر دون إظهار المفاتيح."""
    checks = []
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    # Yahoo Finance test
    try:
        sample = yf.download("EURUSD=X", period="5d", interval="1h",
                            auto_adjust=False, progress=False, threads=False)
        sample = normalize_ohlcv(sample, min_rows=2)
        checks.append({"source": "Yahoo Finance", "status": bool(sample is not None),
                       "detail": f"تم جلب {len(sample)} شمعة" if sample is not None else "لم تصل بيانات كافية"})
    except Exception as e:
        checks.append({"source": "Yahoo Finance", "status": False, "detail": str(e)[:180]})

    # Twelve Data key and endpoint check
    td_key = get_secret("TWELVE_API_KEY", "")
    if not td_key:
        checks.append({"source": "Twelve Data", "status": False, "detail": "المفتاح غير مدخل"})
    else:
        try:
            rr = requests.get("https://api.twelvedata.com/time_series",
                params={"symbol":"EUR/USD","interval":"1h","outputsize":3,
                        "apikey":td_key,"format":"JSON"}, timeout=12)
            payload = rr.json()
            ok = rr.status_code == 200 and "values" in payload and bool(payload["values"])
            detail = f"HTTP {rr.status_code} · {len(payload.get('values', []))} شموع" if ok else str(payload.get("message", payload.get("status", rr.text[:160])))
            checks.append({"source":"Twelve Data", "status":ok, "detail":detail})
        except Exception as e:
            checks.append({"source":"Twelve Data", "status":False, "detail":str(e)[:180]})

    fmp_key = get_secret("FMP_API_KEY", "")
    if not fmp_key:
        checks.append({"source":"FMP Calendar", "status":False, "detail":"المفتاح غير مدخل"})
    else:
        try:
            rr = requests.get("https://financialmodelingprep.com/stable/economic-calendar",
                params={"apikey":fmp_key}, timeout=12)
            payload = rr.json()
            ok = rr.status_code == 200 and isinstance(payload, (list, dict)) and not (isinstance(payload,dict) and "Error" in payload)
            detail = f"HTTP {rr.status_code} · استجابة صالحة" if ok else str(payload)[:180]
            checks.append({"source":"FMP Economic Calendar", "status":ok, "detail":detail})
        except Exception as e:
            checks.append({"source":"FMP Economic Calendar", "status":False, "detail":str(e)[:180]})
    return {"tested_at":now, "checks":checks}


def fetch_analysis_data_with_source(symbol, pair_name):
    """يرجع بيانات التحليل مع اسم المصدر الفعلي وأحدث توقيت للشمعة."""
    for candidate in YF_SYMBOL_ALTERNATIVES.get(symbol, [symbol]):
        df = get_yfinance(candidate, "6mo", "1h")
        if df is not None and len(df) >= 50:
            return df, f"Yahoo Finance ({candidate})"
    df = get_yfinance(sanitize_yf_symbol(symbol), "6mo", "1h")
    if df is not None and len(df) >= 50:
        return df, f"Yahoo Finance ({sanitize_yf_symbol(symbol)})"
    df = get_twelve_data(symbol, "1h", 500)
    if df is not None and len(df) >= 50:
        return df, "Twelve Data"
    return None, "لم يتم العثور على مصدر بيانات صالح"


# ============================================================
# UI
# ============================================================




st.set_page_config(page_title=f"BLACK PYRAMID {APP_VERSION}",
                   page_icon="▲", layout="wide", initial_sidebar_state="expanded")




st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&display=swap');
html, body, [class*="css"] { font-family: 'Inter','Segoe UI',Tahoma,sans-serif; }
body { background: #0a0d13; color: #e8edf5; }
.main-header, .main-title, .main-subtitle,
.metric-card, .metric-label, .metric-value, .metric-sub,
.tool-card, .tool-name, .tool-value, .tool-desc,
.section-title, .footer-style,
div[data-testid="stMetric"] label, div[data-testid="stMetric"] .stMetricValue,
div[data-testid="stDataFrame"] th, div[data-testid="stDataFrame"] td { direction: rtl; }
[data-testid="collapsedControl"], [data-testid="stSidebarCollapsedControl"],
button[kind="header"] { position: fixed !important; left: 12px !important;
    right: auto !important; top: 14px !important; z-index: 999999 !important;
    background: rgba(230,200,124,0.08) !important;
    border: 1px solid rgba(230,200,124,0.25) !important;
    border-radius: 50% !important; width: 40px !important; height: 40px !important;
    display: flex !important; align-items: center !important;
    justify-content: center !important; transition: all 0.25s ease !important; }
[data-testid="collapsedControl"]:hover, [data-testid="stSidebarCollapsedControl"]:hover,
button[kind="header"]:hover { background: rgba(230,200,124,0.2) !important;
    border-color: rgba(230,200,124,0.6) !important; transform: scale(1.05) !important; }
[data-testid="stSidebar"] { direction: rtl; }
[data-testid="stSidebar"] > div:first-child { direction: rtl; }
.hero { background: radial-gradient(circle at 20% 30%, rgba(230,200,124,0.08), transparent 60%),
    radial-gradient(circle at 80% 70%, rgba(124,212,160,0.06), transparent 60%),
    linear-gradient(145deg, #10141c, #0d1017);
    padding: 18px 26px; border-radius: 20px;
    border: 1px solid rgba(230,200,124,0.12);
    box-shadow: 0 12px 30px rgba(0,0,0,0.55);
    position: relative; overflow: hidden; }
.hero::before { content:''; position:absolute; top:0; left:0; right:0; height:3px;
    background: linear-gradient(90deg, transparent, #e6c87c, #7cd4a0, #e6c87c, transparent); }
.hero-title { font-size: 2rem; font-weight: 800; color: #e6c87c;
    letter-spacing: 3px; margin: 0; line-height: 1.1;
    text-shadow: 0 0 30px rgba(230,200,124,0.35); }
.hero-sub { color: #8b95a8; margin-top: 8px; font-size: 0.82rem;
    font-weight: 300; letter-spacing: 0.3px; line-height: 1.4; }
.hero-badge { display: inline-block; padding: 3px 12px; border-radius: 40px;
    background: rgba(230,200,124,0.1); color: #e6c87c; font-size: 0.7rem;
    font-weight: 600; border: 1px solid rgba(230,200,124,0.25);
    margin-left: 6px; letter-spacing: 1px; }
.hero-badge-gate { display: inline-block; padding: 3px 12px;
    border-radius: 40px; background: rgba(124,212,160,0.15); color: #7cd4a0;
    font-size: 0.7rem; font-weight: 700;
    border: 1px solid rgba(124,212,160,0.5);
    margin-left: 6px; letter-spacing: 1.5px; }
.hero-badge-mode { display: inline-block; padding: 3px 12px;
    border-radius: 40px; background: rgba(230,200,124,0.2); color: #e6c87c;
    font-size: 0.7rem; font-weight: 700;
    border: 1px solid rgba(230,200,124,0.6);
    margin-left: 6px; letter-spacing: 1.5px; text-transform: uppercase; }
.section-title { font-size: 1.4rem; font-weight: 700; color: #e6c87c;
    margin: 32px 0 18px 0; padding-bottom: 12px;
    border-bottom: 1px solid rgba(230,200,124,0.15); }
.section-title span { color: #6b7488; font-size: 0.85rem; font-weight: 400; }
.tool-card { background: linear-gradient(145deg, #10141c, #0d1017);
    padding: 20px; border-radius: 16px;
    border: 1px solid rgba(255,255,255,0.05);
    box-shadow: 0 6px 16px rgba(0,0,0,0.35);
    transition: all 0.25s ease; height: 100%; }
.tool-card:hover { border-color: rgba(230,200,124,0.3); transform: translateY(-3px);
    box-shadow: 0 12px 28px rgba(0,0,0,0.5); }
.tool-name { color: #e6c87c; font-size: 0.85rem; font-weight: 700;
    letter-spacing: 1px; text-transform: uppercase; margin-bottom: 10px; }
.tool-value { color: #e8edf5; font-size: 1.3rem; font-weight: 700; }
.tool-desc { color: #8892a5; font-size: 0.82rem; margin-top: 8px; line-height: 1.5; }
div.stButton > button { background: linear-gradient(145deg, #1a2130, #131821);
    color: #e8edf5; border: 1px solid rgba(230,200,124,0.2);
    border-radius: 40px; padding: 0.7rem 1.8rem; font-weight: 500;
    letter-spacing: 0.3px; transition: all 0.25s ease;
    box-shadow: 0 6px 16px rgba(0,0,0,0.4); width: 100%; }
div.stButton > button:hover { background: linear-gradient(145deg, #263049, #1a2233);
    border-color: rgba(230,200,124,0.55); color: #fff;
    transform: translateY(-1px); box-shadow: 0 10px 24px rgba(0,0,0,0.6); }
div[data-testid="stMetric"] { background: linear-gradient(145deg, #10141c, #0d1017);
    padding: 16px 18px; border-radius: 16px;
    border: 1px solid rgba(255,255,255,0.05); }
div[data-testid="stMetric"] label { color: #7d879c !important;
    font-size: 0.78rem !important; text-transform: uppercase;
    letter-spacing: 1px; font-weight: 600; }
div[data-testid="stMetric"] .stMetricValue { color: #e8edf5 !important;
    font-weight: 700 !important; }
div[data-testid="stTextInput"] > label { color: #e6c87c !important;
    font-weight: 600 !important; font-size: 0.85rem !important;
    letter-spacing: 0.5px; }
div[data-testid="stTextInput"] > div > div > input {
    background: linear-gradient(145deg, #10141c, #0d1017) !important;
    border: 1px solid rgba(230,200,124,0.25) !important;
    border-radius: 12px !important; color: #e8edf5 !important;
    padding: 10px 14px !important; }
div[data-testid="stTextInput"] > div > div > input:focus {
    border-color: rgba(230,200,124,0.55) !important;
    box-shadow: 0 0 0 2px rgba(230,200,124,0.15) !important; }
hr { border: none; height: 1px;
    background: linear-gradient(90deg, transparent, rgba(230,200,124,0.15), transparent);
    margin: 30px 0; }
.footer-style { text-align: center; color: #4a5266; padding: 40px 0 20px;
    border-top: 1px solid rgba(255,255,255,0.04);
    margin-top: 40px; font-size: 0.85rem; letter-spacing: 0.5px; }
details { background: #0d1017 !important; border-radius: 16px !important;
    border: 1px solid rgba(255,255,255,0.05) !important; }
/* V2012 Premium Trading Terminal skin */
:root { --bp-gold:#d9a441; --bp-gold2:#f6d477; --bp-green:#16c784;
         --bp-red:#ff5c68; --bp-bg:#07090d; --bp-panel:#0c1119; }
.stApp { background: radial-gradient(ellipse at 60% -10%, rgba(212,160,65,.10), transparent 45%),
          linear-gradient(180deg,#07090d 0%,#090d13 45%,#07090d 100%); }
[data-testid="stSidebar"] { background:linear-gradient(180deg,#090b10,#0c1118 55%,#080a0e) !important;
    border-left:1px solid rgba(217,164,65,.18); }
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p { color:#aeb8c9; }
[data-testid="stSidebar"] h1, [data-testid="stSidebar"] h2, [data-testid="stSidebar"] h3 { color:var(--bp-gold2); }
[data-testid="stSidebar"] div[data-testid="stButton"] button { border-radius:12px; text-align:right; }
.block-container { padding-top:1.25rem !important; padding-bottom:2.5rem !important;
    max-width:1600px; }
.hero { background:linear-gradient(125deg,rgba(20,23,30,.97),rgba(9,12,17,.97) 62%,rgba(33,25,13,.8));
    border:1px solid rgba(217,164,65,.26); border-radius:22px; padding:24px 28px;
    box-shadow:0 18px 45px rgba(0,0,0,.48),inset 0 1px rgba(255,255,255,.025); }
.hero::before { height:2px; background:linear-gradient(90deg,transparent,var(--bp-gold),#fff0b0,var(--bp-gold),transparent); }
.hero-title { color:var(--bp-gold2); font-size:clamp(1.6rem,2.4vw,2.5rem); letter-spacing:2px; }
.hero-sub { color:#9aa5b7; }
.hero-badge { background:rgba(217,164,65,.10); border-color:rgba(217,164,65,.3); }
.section-title { display:flex; align-items:center; gap:10px; font-size:1.12rem;
    color:#f0ca76; margin:26px 0 14px; padding:0 0 11px;
    border-bottom:1px solid rgba(217,164,65,.17); }
.section-title span { font-size:.72rem; color:#6f7b8d; margin-right:auto; }
div[data-testid="stMetric"] { background:linear-gradient(145deg,#111722,#0b1017);
    border:1px solid rgba(217,164,65,.13); border-radius:15px; padding:14px 16px;
    box-shadow:0 8px 22px rgba(0,0,0,.22); }
div[data-testid="stMetric"] .stMetricValue { color:#f4f5f7 !important; }
div[data-testid="stMetric"] label { color:#8d9aab !important; }
div.stButton>button { background:linear-gradient(130deg,#292114,#17140f);
    border:1px solid rgba(217,164,65,.35); border-radius:13px; min-height:44px; }
div.stButton>button:hover { background:linear-gradient(130deg,#3a2c17,#201a11); border-color:#e5bd64; }
[data-testid="stExpander"] { background:rgba(12,16,23,.72); border:1px solid rgba(217,164,65,.12); border-radius:14px; }
[data-testid="stDataFrame"] { border:1px solid rgba(217,164,65,.15); border-radius:12px; overflow:hidden; }
[data-testid="stAlert"] { border-radius:13px; }
[data-testid="stSelectSlider"] label, [data-testid="stSelectbox"] label,
[data-testid="stRadio"] label { color:#d9b86e !important; }
/* section navigation anchors */
.bp-anchor { scroll-margin-top:85px; }
@media(max-width:900px) { .block-container {padding-left:1rem!important;padding-right:1rem!important;}
    .hero {padding:16px;border-radius:16px;} .hero-title{letter-spacing:1px;} }
@media(max-width:700px) {
  /* Responsive layout: columns wrap instead of shrinking into unreadable cards */
  [data-testid="stHorizontalBlock"] { display:flex !important; flex-wrap:wrap !important;
      align-items:stretch !important; gap:.55rem !important; }
  [data-testid="stHorizontalBlock"] > [data-testid="column"] {
      flex:1 1 calc(50% - .55rem) !important; width:calc(50% - .55rem) !important;
      min-width:calc(50% - .55rem) !important; max-width:calc(50% - .25rem) !important; }
  div[data-testid="stMetric"] { padding:10px 11px !important; min-height:82px; }
  div[data-testid="stMetric"] label { font-size:.68rem !important; letter-spacing:.35px !important;
      white-space:normal !important; line-height:1.25 !important; }
  div[data-testid="stMetric"] .stMetricValue { font-size:clamp(1.05rem,5vw,1.55rem) !important;
      white-space:normal !important; overflow-wrap:anywhere !important; line-height:1.2 !important; }
  div[data-testid="stMetric"] [data-testid="stMetricDelta"] {font-size:.72rem !important; white-space:normal !important;}
  .section-title {font-size:1rem !important; margin:20px 0 12px !important;}
  .hero {padding:13px !important;} .hero-title{font-size:1.45rem !important;}
  .hero-sub{font-size:.72rem !important; line-height:1.55 !important;}
  .tool-card {padding:12px !important;}
  [data-testid="stDataFrame"], [data-testid="stTable"] {max-width:100% !important; overflow-x:auto !important;}
  [data-testid="stDataFrame"] iframe {max-width:100% !important;}
  [data-testid="stExpander"] details, [data-testid="stExpander"] summary {font-size:.9rem !important;}
  div.stButton>button {padding:.58rem .8rem !important; font-size:.88rem !important;}
}
@media(max-width:380px) {
  .block-container {padding-left:.55rem!important;padding-right:.55rem!important;}
  [data-testid="stHorizontalBlock"] {gap:.4rem !important;}
  [data-testid="stHorizontalBlock"] > [data-testid="column"] {
      flex-basis:calc(50% - .4rem) !important; min-width:calc(50% - .4rem) !important;
      width:calc(50% - .4rem) !important; }
  div[data-testid="stMetric"] {padding:8px !important;}
  div[data-testid="stMetric"] label {font-size:.62rem !important;}
}
</style>
""", unsafe_allow_html=True)








# ═══════════════════════════════════════════════
# V2012 PREMIUM SIDEBAR NAVIGATION
# ═══════════════════════════════════════════════
with st.sidebar:
    st.markdown("""<div style='padding:10px 6px 18px;text-align:center'>
      <div style='font-size:2.2rem;color:#e6c36b;text-shadow:0 0 22px #8a6428'>▲</div>
      <div style='font-size:1.15rem;font-weight:900;letter-spacing:1.5px;color:#e6c36b'>BLACK PYRAMID</div>
      <div style='font-size:.72rem;color:#8490a2;letter-spacing:2px'>THREE-SCHOOL ANALYSIS</div>
      <div style='margin-top:10px;padding:5px 10px;border:1px solid #57421f;border-radius:20px;color:#d8b35c;font-size:.68rem'>SMC · VP · FUNDAMENTAL</div>
    </div>""", unsafe_allow_html=True)
    st.markdown("---")
    st.markdown("**التنقل السريع**")
    st.markdown("""[⌂ الرئيسية](#bp-home)  
[⚙ مفاتيح البيانات](#bp-keys)  
[◎ تحليل الزوج](#bp-pair)""", unsafe_allow_html=True)
    st.markdown("---")
    st.caption("SMC + Volume Profile + Fundamental فقط")

# ═══════════════════════════════════════════════
# HERO
# ═══════════════════════════════════════════════
st.markdown('<div id="bp-home" class="bp-anchor"></div>', unsafe_allow_html=True)
_logo = load_logo_b64()
hl, hr = st.columns([1.15, 1.6])
with hl:
    if _logo:
        st.markdown(f"""
        <div class="hero">
            <img src="data:image/png;base64,{_logo}" alt="BP"
                 style="width: 190px; max-width: 100%; height: auto;
                        display: block; filter: drop-shadow(0 6px 20px rgba(230,200,124,0.3));">
            <div class="hero-sub" style="margin-top: 8px;">
                Institutional Analysis Terminal
                <span class="hero-badge">{APP_VERSION}</span>
                <span class="hero-badge-mode">SMC · VP · FUNDAMENTAL</span>
            </div>
        </div>""", unsafe_allow_html=True)
    else:
        st.markdown(f"""
        <div class="hero">
            <div class="hero-title">▲ BLACK PYRAMID</div>
            <div class="hero-sub" style="margin-top: 8px;">
                Institutional Analysis Terminal
                <span class="hero-badge">{APP_VERSION}</span>
                <span class="hero-badge-mode">SMC · VP · FUNDAMENTAL</span>
            </div>
        </div>""", unsafe_allow_html=True)




with hr:
    st.markdown('<div style="height: 32px;"></div>', unsafe_allow_html=True)
    br = st.columns([1, 1])
    with br[0]:
        if st.button("🔄 تحديث", width="stretch", key="btn_ref"):
            st.session_state.economic_events = get_fmp_economic_calendar()
            st.cache_data.clear()
            st.toast("✅ تم التحديث")
    with br[1]:
        if st.button("🧭 تحديث بيانات التحليل", width="stretch", key="btn_update_market"):
            st.cache_data.clear()
            st.rerun()








st.markdown("""<div style='margin:12px 0;padding:10px 14px;border:1px solid rgba(217,164,65,.16);border-radius:12px;background:#0b1017;display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap'>
<span style='color:#a9b5c6;font-size:.78rem'>● <span style='color:#16c784'>READY · ENGINE STATUS</span></span>
<span style='color:#d7b563;font-size:.78rem'>SMC · VOLUME PROFILE · FUNDAMENTAL</span>
<span style='color:#7f8b9e;font-size:.78rem'>THREE-SCHOOL ANALYSIS</span></div>""", unsafe_allow_html=True)

# ═══════════════════════════════════════════════
# API KEYS SECTION
# ═══════════════════════════════════════════════
st.markdown('<div id="bp-keys" class="bp-anchor"></div>', unsafe_allow_html=True)
st.markdown('<div class="section-title">🔑 مفاتيح المصادر <span>API Keys · Data Sources</span></div>',
            unsafe_allow_html=True)
st.caption("أدخل مفاتيح API لجلب البيانات من مصادر إضافية. "
           "يتم الحفظ في الجلسة الحالية فقط (Session).")




if "_td_api_input" not in st.session_state:
    st.session_state._td_api_input = get_secret("TWELVE_API_KEY", "")
if "_fmp_api_input" not in st.session_state:
    st.session_state._fmp_api_input = get_secret("FMP_API_KEY", "")




kc1, kc2 = st.columns(2)
with kc1:
    td_val = st.text_input(
        "TwelveData API Key",
        type="password",
        key="_td_api_input",
        placeholder="مفتاح TwelveData للأسعار",
        help="بديل مجاني: yfinance (مدمج). TwelveData يعطي دقة أعلى للفوركس.")
    _td_status = "✅ نشط" if td_val else "⚪ غير مفعّل (يستخدم yfinance)"
    st.caption(f"الحالة: {_td_status}")




with kc2:
    fmp_val = st.text_input(
        "FMP API Key",
        type="password",
        key="_fmp_api_input",
        placeholder="مفتاح Financial Modeling Prep للتقويم",
        help="مطلوب فقط لجلب التقويم الاقتصادي.")
    _fmp_status = "✅ نشط" if fmp_val else "⚪ غير مفعّل"
    st.caption(f"الحالة: {_fmp_status}")




_test_col, _test_info = st.columns([1, 2])
with _test_col:
    if st.button("🔍 اختبار المفاتيح ومصادر البيانات", key="btn_test_keys", width="stretch"):
        with st.spinner("يتم اختبار الاتصالات وجلب بيانات تجريبية..."):
            st.session_state.key_test_results = test_api_and_data_sources()
            st.session_state.key_test_time = st.session_state.key_test_results["tested_at"]
with _test_info:
    st.caption("الاختبار يتحقق من الاستجابة وجلب بيانات فعلية، وليس فقط وجود المفتاح.")

if st.session_state.get("key_test_results"):
    _test = st.session_state.key_test_results
    _good = sum(1 for _c in _test["checks"] if _c["status"])
    st.markdown(f"**نتيجة الاختبار:** {_good}/{len(_test['checks'])} مصادر ناجحة · {_test['tested_at']}")
    for _c in _test["checks"]:
        if _c["status"]:
            st.success(f"✅ {_c['source']}: {_c['detail']}")
        else:
            st.warning(f"⚠️ {_c['source']}: {_c['detail']}")




_changed = False
if td_val != st.session_state.get("TWELVE_API_KEY", ""):
    st.session_state.TWELVE_API_KEY = td_val
    _changed = True
if fmp_val != st.session_state.get("FMP_API_KEY", ""):
    st.session_state.FMP_API_KEY = fmp_val
    _changed = True
if _changed:
    st.cache_data.clear()








# ═══════════════════════════════════════════════
# SELECTED PAIR ANALYSIS
# ═══════════════════════════════════════════════


def render_smc_visual_setup(df, setup=None, pair_name=""):
    """Mobile-friendly SMC map: capped markers, hover details, optional layers."""
    if df is None or len(df) < 10:
        st.info("لا توجد شموع كافية لرسم خريطة SMC.")
        return

    with st.expander("⚙️ إعدادات وضوح خريطة SMC", expanded=False):
        c1, c2, c3 = st.columns(3)
        show_structure = c1.checkbox("BOS / MSS", value=True, key=f"smc_struct_{pair_name}")
        show_sweeps = c2.checkbox("Liquidity Sweeps", value=True, key=f"smc_sweep_{pair_name}")
        show_zones = c3.checkbox("OB / FVG", value=True, key=f"smc_zones_{pair_name}")
        event_limit = st.slider("عدد أحدث العلامات لكل نوع", 1, 8, 3, key=f"smc_cap_{pair_name}")
        show_levels = st.checkbox("إظهار BSL / SSL", value=True, key=f"smc_levels_{pair_name}")

    d = df.tail(100).copy()
    fig = go.Figure()
    fig.add_trace(go.Candlestick(x=d.index, open=d["open"], high=d["high"],
                                 low=d["low"], close=d["close"], name="Price"))
    markers = [
        ("liquidity_sweep_bearish", "Sweep High", "triangle-down", "#F5D547", "high", show_sweeps),
        ("liquidity_sweep_bullish", "Sweep Low", "triangle-up", "#4D8EFF", "low", show_sweeps),
        ("mss_bearish", "MSS / CHoCH ↓", "x", "#FF6677", "high", show_structure),
        ("mss_bullish", "MSS / CHoCH ↑", "x", "#53D6A2", "low", show_structure),
        ("bos_bearish", "BOS ↓", "diamond", "#E98591", "high", show_structure),
        ("bos_bullish", "BOS ↑", "diamond", "#65D6AA", "low", show_structure),
    ]
    for col, label, symbol, color, ycol, enabled in markers:
        if enabled and col in d.columns:
            ev = d[d[col].fillna(False).astype(bool)].tail(event_limit)
            if not ev.empty:
                fig.add_trace(go.Scatter(
                    x=ev.index, y=ev[ycol], mode="markers",
                    marker=dict(symbol=symbol, size=9, color=color, line=dict(width=0.5, color="#111")),
                    name=label, hovertemplate=f"{label}<br>%{{x}}<br>Price: %{{y}}<extra></extra>"))

    if show_zones:
        for col, lo_col, hi_col, color, label in [
            ("order_block_bearish", "ob_low", "ob_high", "rgba(220,55,75,0.16)", "Bearish OB"),
            ("order_block_bullish", "ob_low", "ob_high", "rgba(40,170,120,0.16)", "Bullish OB"),
            ("fvg_bearish", "fvg_bear_low", "fvg_bear_high", "rgba(210,70,80,0.13)", "Bearish FVG"),
            ("fvg_bullish", "fvg_bull_low", "fvg_bull_high", "rgba(50,130,230,0.13)", "Bullish FVG")]:
            if col in d.columns and lo_col in d.columns and hi_col in d.columns:
                inds = d.index[d[col].fillna(False).astype(bool)].tolist()[-1:]
                for ix in inds:
                    lo = safe_float(d.loc[ix, lo_col], np.nan); hi = safe_float(d.loc[ix, hi_col], np.nan)
                    if np.isfinite(lo) and np.isfinite(hi) and hi > lo:
                        fig.add_shape(type="rect", x0=ix, x1=d.index[-1], y0=lo, y1=hi,
                                      fillcolor=color, line=dict(width=1, color=color))
                        fig.add_trace(go.Scatter(x=[ix, d.index[-1]], y=[hi, hi], mode="lines",
                            line=dict(width=0), showlegend=False, hoverinfo="skip"))
                        # Zone label is in hover only to avoid covering candles.
                        fig.add_trace(go.Scatter(x=[ix], y=[hi], mode="markers", marker=dict(size=1, opacity=0),
                            name=label, hovertemplate=f"{label}<br>Low: {lo:.5f}<br>High: {hi:.5f}<extra></extra>"))

    if show_levels:
        for col, label, color in [("bsl", "BSL", "#E3C64A"), ("ssl", "SSL", "#4F8CFF")]:
            if col in d.columns:
                vals = d[col].dropna()
                if len(vals):
                    level = float(vals.iloc[-1])
                    fig.add_hline(y=level, line_dash="dot", line_color=color, line_width=1,
                                  annotation_text=f"{label} {level:.5f}", annotation_position="left",
                                  annotation_font_size=9)

    setup = setup or {}
    zl = safe_float(setup.get("zone_low"), np.nan); zh = safe_float(setup.get("zone_high"), np.nan)
    if np.isfinite(zl) and np.isfinite(zh) and zh > zl:
        fig.add_shape(type="rect", x0=d.index[-1], x1=d.index[-1], y0=zl, y1=zh,
                      fillcolor="rgba(220,170,45,0.24)", line=dict(color="#D5AF37", dash="dash"))
        fig.add_trace(go.Scatter(x=[d.index[-1]], y=[zh], mode="markers", marker=dict(size=8, color="#D5AF37"),
            name="Current Setup FVG", hovertemplate=f"Setup FVG<br>Low: {zl:.5f}<br>High: {zh:.5f}<extra></extra>"))
    tgt = safe_float(setup.get("target"), np.nan)
    if np.isfinite(tgt):
        fig.add_hline(y=tgt, line_dash="dash", line_color="#77A6FF", line_width=1,
                      annotation_text=f"Target {tgt:.5f}", annotation_position="left", annotation_font_size=9)

    fig.update_layout(title=dict(text=f"{pair_name} · SMC MAP", font=dict(size=14)), template="plotly_dark",
        height=500, margin=dict(l=8, r=8, t=40, b=35), xaxis_rangeslider_visible=False,
        legend=dict(orientation="h", y=-0.12, font=dict(size=9)), uirevision=f"smc-{pair_name}",
        font=dict(size=10), dragmode="pan")
    fig.update_xaxes(showgrid=False, tickfont=dict(size=9), automargin=True)
    fig.update_yaxes(showgrid=True, gridcolor="rgba(120,120,120,0.12)", tickfont=dict(size=9), automargin=True)
    st.plotly_chart(fig, use_container_width=True, config={"displaylogo":False, "scrollZoom":True,
        "modeBarButtonsToRemove":["select2d", "lasso2d"]})
    st.caption("تم تقليل العلامات وإلغاء النصوص فوق الشموع. اضغط/مرّر على العلامة لمعرفة الحدث والسعر. المناطق احتمالية وليست توصية دخول.")


st.markdown('<div id="bp-pair" class="bp-anchor"></div>', unsafe_allow_html=True)
st.markdown('<div class="section-title">تحليل الزوج المختار · SMC / Volume Profile / Fundamental</div>', unsafe_allow_html=True)
_pair_names = list(PAIRS.keys())
_selected = st.select_slider("اختر الزوج", options=_pair_names, value=st.session_state.get("selected_pair", _pair_names[0]), key="pair_slider")
st.session_state.selected_pair = _selected
_sel_symbol = PAIRS[_selected]
if st.button(f"تحليل {_selected}", key="btn_analyze_selected", width="stretch"):
    with st.spinner(f"يتم تحليل {_selected} باستخدام SMC وVolume Profile والتحليل الأساسي فقط..."):
        _sdf, _source = fetch_analysis_data_with_source(_sel_symbol, _selected)
        if _sdf is not None and len(_sdf) >= 50:
            _spot, _chg = get_spot_price(_sel_symbol)
            if _spot is None: _spot = float(_sdf["close"].iloc[-1])
            _mtf_bias, _mtf_conf, _mtfd = get_mtf_analysis(_sel_symbol, _selected)
            _engine = independent_opportunity_engine(_sdf, _spot, _selected, _sel_symbol, _mtfd)
            _primary = _engine.get("primary")
            _result = {"signal": _primary["direction"] if _primary else "WAIT",
                "confidence": _primary["confidence"] if _primary else 0.0,
                "levels": _primary.get("levels") if _primary else None,
                "independent_opportunity": _primary, "smc_setup": _engine.get("smc_setup", {}),
                "volume_profile": _engine.get("volume_profile", {}),
                "volume_profile_message": _engine.get("volume_profile_message", ""),
                "fundamental": _engine.get("fundamental", {}),
                "mtf_details": _mtfd, "diagnostic_reasons": _engine.get("diagnostics", {}).get("rejections", []),
                "df": _engine.get("smc_df"), "smc_data_source": _engine.get("smc_data_source", "—")}
            _freshness = assess_data_freshness(_sdf.index[-1], max_age_hours=8.0)
            st.session_state.selected_pair_analysis = {"pair": _selected, "symbol": _sel_symbol,
                "result": _result, "source": _source, "data_time": str(_engine.get("smc_df").index[-1]) if _engine.get("smc_df") is not None else str(_sdf.index[-1]),
                "analysis_time": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
                "freshness": _freshness, "price": _spot, "raw_df": _sdf}
        else:
            st.session_state.selected_pair_analysis = {"pair": _selected, "error": "تعذر جلب بيانات كافية.",
                "source": _source, "analysis_time": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")}
        st.rerun()

_pair_analysis = st.session_state.get("selected_pair_analysis")
if _pair_analysis and _pair_analysis.get("pair") == _selected:
    if _pair_analysis.get("error"):
        st.error(_pair_analysis["error"])
        st.caption(f"المصدر: {_pair_analysis.get('source','—')} · وقت التحليل: {_pair_analysis.get('analysis_time','—')}")
    else:
        _ar = _pair_analysis["result"]; _sig = _ar.get("signal", "WAIT"); _levels = _ar.get("levels") or {}
        _color = "#16c784" if _sig == "BUY" else "#ff5c68" if _sig == "SELL" else "#d9a441"
        st.markdown(f"<div style='padding:16px;border:1px solid {_color};border-radius:12px'><b style='color:{_color};font-size:1.5rem'>{_selected} · {_sig}</b>　الثقة: {_ar.get('confidence',0):.1f}%</div>", unsafe_allow_html=True)
        c1,c2,c3 = st.columns(3)
        c1.metric("السعر الحالي", fmt_price(_pair_analysis["price"], _selected))
        c2.metric("مصدر البيانات", _pair_analysis.get("source", "—"))
        c3.metric("آخر شمعة", _pair_analysis.get("data_time", "—"))
        st.caption(f"وقت التحليل: {_pair_analysis.get('analysis_time','—')}")
        st.markdown("### خطة الصفقة الفنية")
        if _levels:
            a,b,c,d,e = st.columns(5)
            a.metric("Entry", fmt_price(_levels.get("entry"), _selected))
            b.metric("SL الهيكلي", fmt_price(_levels.get("stop_loss"), _selected))
            c.metric("TP1", fmt_price(_levels.get("target1"), _selected))
            d.metric("TP2", fmt_price(_levels.get("target2"), _selected))
            e.metric("TP3", fmt_price(_levels.get("target3"), _selected))
        else:
            st.warning("لا توجد صفقة: " + "؛ ".join(_ar.get("diagnostic_reasons", [])))
        st.caption(f"بيانات إعداد SMC: M15 · المصدر: {_ar.get('smc_data_source','—')}")
        st.markdown("### SMC · تسلسل النموذج")
        _setup = _ar.get("smc_setup", {}) or {}
        st.write(f"الحالة: **{_setup.get('label','—')}** · الاتجاه: **{_setup.get('direction','—')}**")
        st.write(_setup.get("details", []))
        _chart_df = _ar.get("df")
        if _chart_df is not None: render_smc_visual_setup(_chart_df, _setup, _selected)
        st.markdown("### Volume Profile · M15")
        _vp = _ar.get("volume_profile", {}) or {}
        if _vp.get("available"):
            v1,v2,v3 = st.columns(3)
            v1.metric("POC", fmt_price(_vp.get("poc"), _selected))
            v2.metric("VAH", fmt_price(_vp.get("vah"), _selected))
            v3.metric("VAL", fmt_price(_vp.get("val"), _selected))
            st.caption(f"المصدر: {_vp.get('source','—')} · مزود البيانات: {_vp.get('data_source','—')} · {_ar.get('volume_profile_message','')}")
        else: st.warning(f"Volume Profile غير متاح: {_vp.get('source','—')}")
        st.markdown("### Fundamental Analysis")
        _fund = _ar.get("fundamental", {}) or {}
        if _fund:
            f1,f2,f3 = st.columns(3)
            f1.metric("Fundamental BUY", f"{_fund.get('buy',0):.1f}/100")
            f2.metric("Fundamental SELL", f"{_fund.get('sell',0):.1f}/100")
            f3.metric("الاتجاه الأساسي", _fund.get("bias", "غير متاح"))
            st.write(f"**فروق الفائدة:** {_fund.get('rate_details','غير متاح')}")
            _bond = _fund.get("bond_yields", {}) or {}
            st.write(f"**عوائد السندات الأمريكية:** 10Y={_bond.get('us10y','—')} · 5Y={_bond.get('us5y','—')} · 30Y={_bond.get('us30y','—')} · الاتجاه={_bond.get('us10y_trend','—')}")
            if _fund.get("details"): st.dataframe(pd.DataFrame(_fund["details"]), hide_index=True, use_container_width=True)
            st.caption("قوة العملات من تغيرات أزواج العملات المتاحة. فروق الفائدة تعتمد على القيم المرجعية المعرّفة في إعدادات الملف وليست تحديثًا مباشرًا من البنوك المركزية.")
        else: st.info("بيانات التحليل الأساسي غير متاحة في هذه المحاولة.")
        st.markdown("### MTF Structure")
        _mtfd = _ar.get("mtf_details", {}) or {}; _rows=[]
        for tf, label in (("H4","الاتجاه العام"),("H1","بناء السيناريو"),("M15","النموذج والفوليوم"),("M5","تأكيد الدخول")):
            z = _mtfd.get(tf, {})
            _rows.append({"الفريم":tf, "الدور":label, "الاتجاه الهيكلي":z.get("bias","—"),
                "BOS / CHoCH":z.get("bos_mss","—"), "المصدر":z.get("source","—"),
                "البيانات": "متاحة" if z.get("available") else "غير متاحة", "آخر شمعة":z.get("data_time","—")})
        st.dataframe(pd.DataFrame(_rows), hide_index=True, use_container_width=True)
        if _ar.get("diagnostic_reasons"): st.warning("أسباب عدم إصدار الإشارة: " + "؛ ".join(_ar["diagnostic_reasons"]))

# الأخبار للعرض والمراجعة اليدوية فقط؛ لا تدخل في قرار الإشارة.
with st.expander("الأخبار الاقتصادية · مراجعة يدوية فقط", expanded=False):
    _events = st.session_state.get("economic_events", [])
    if isinstance(_events, pd.DataFrame) and not _events.empty: st.dataframe(_events, use_container_width=True, hide_index=True)
    elif isinstance(_events, list) and _events: st.dataframe(pd.DataFrame(_events), use_container_width=True, hide_index=True)
    else: st.caption("لا توجد أخبار محمّلة حاليًا. استخدم زر التحديث لمراجعة التقويم.")

# ═══════════════════════════════════════════════
# FOOTER + STOP
# ═══════════════════════════════════════════════
st.markdown(f"""
<div class="footer-style">
    ▲ BLACK PYRAMID {APP_VERSION} ▲<br>
    SMC Structure · Volume Profile · Fundamental Analysis · Selected Pair Only
</div>
""", unsafe_allow_html=True)




st.stop()