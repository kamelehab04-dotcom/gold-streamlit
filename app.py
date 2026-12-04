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
from plotly.subplots import make_subplots




try:
    from sklearn.linear_model import LogisticRegression
    from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
    from sklearn.preprocessing import StandardScaler
    from sklearn.model_selection import (train_test_split, GridSearchCV,
                                          RandomizedSearchCV, StratifiedKFold)
    from sklearn.metrics import (accuracy_score, roc_auc_score, confusion_matrix,
                                  log_loss, f1_score, precision_score, recall_score)
    SKLEARN_AVAILABLE = True
except ImportError:
    SKLEARN_AVAILABLE = False




try:
    import xgboost as xgb
    XGBOOST_AVAILABLE = True
except ImportError:
    XGBOOST_AVAILABLE = False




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




APP_VERSION = "v2019.1+300-POINT-OPPORTUNITY-ENGINE"




MODE = "relaxed"
MAX_STRONG_TRADES = 3

# Fixed target measured in broker-style points (not conventional pip terminology).
# Example: most 5-digit FX quotes use 0.00001, so 300 points = 0.00300.
BASE_TARGET_POINTS = 300
TARGET_POINT_SIZE = {
    "forex": 0.00001,
    "jpy": 0.001,
    "gold": 0.01,
    "silver": 0.001,
    "dxy": 0.001,
    "crypto": 0.1,
}




_GATE_PRESETS = {
    "strict":   {"gate": 80.0, "a_plus": 85.0, "a": 80.0, "b": 72.0,
                 "c": 65.0, "gap": 15, "cs_a_plus": 80, "cs_a": 80,
                 "cs_b": 65, "cs_c": 55},
    "balanced": {"gate": 75.0, "a_plus": 82.0, "a": 75.0, "b": 68.0,
                 "c": 60.0, "gap": 12, "cs_a_plus": 78, "cs_a": 75,
                 "cs_b": 62, "cs_c": 52},
    "relaxed":   {"gate": 68.0, "a_plus": 80.0, "a": 72.0, "b": 65.0,
                 "c": 55.0, "gap": 8, "cs_a_plus": 72, "cs_a": 68,
                 "cs_b": 58, "cs_c": 48},
}
_p = _GATE_PRESETS.get(MODE, _GATE_PRESETS["balanced"])




A_PLUS_MIN          = _p["a_plus"]
A_MIN               = _p["a"]
B_MIN               = _p["b"]
C_MIN               = _p["c"]
MIN_SIGNAL_GAP      = _p["gap"]
MIN_EMIT_CONFIDENCE = _p["gate"]
MIN_ANALYSIS_COMPLETENESS = 55.0




PENALTY_MTF_AGAINST    = 8.0
PENALTY_RANGE_REGIME   = 6.0
PENALTY_WEAK_CANDLE    = 5.0
PENALTY_WEEKLY_AGAINST = 4.0
MAX_SOFT_PENALTY       = 8.0
SOFT_PENALTY_TOP_N     = 3




MIN_RR_TP1 = 0.80
MIN_RR_TP2 = 1.30
MIN_RR_TP3 = 1.90




CORRELATION_WINDOW_DAYS = 30
CORRELATION_THRESHOLD = 0.70




SENTIMENT_EXTREME_LONG = 75
SENTIMENT_EXTREME_SHORT = 25




ML_MIN_TRADES = 30
ML_TEST_SIZE = 0.25
ML_FEATURE_SELECTION_THRESHOLD = 0.02
ML_CV_FOLDS = 5




TUNING_MODE = "randomized"
TUNING_N_ITER = 20
TUNING_CV_FOLDS = 5
TUNING_SCORING = "roc_auc"
TUNING_N_JOBS = -1




SL_MIN_DIST_ATR = 0.25
SL_MAX_DIST_ATR = 1.50
SL_BUFFER_ATR = 0.20




ML_FEATURE_NAMES = [
    "structure", "trend", "momentum", "volume", "context",
    "mtf_conf", "confirmation", "raw_conf", "regime_enc", "session_enc",
    "mtf_match", "weekly_match", "htf_match", "session_match",
    "fund_buy", "fund_sell", "ccy_diff", "rate_diff",
    "ema200_dist", "atr_ratio", "bb_position", "vwap_dist",
    "rsi_val", "macd_hist_norm", "body_ratio", "wick_ratio",
    "consec_bars", "candles_since_bos", "divergence_flag", "vol_ratio",
]




PARAM_GRIDS = {
    "LogisticRegression": {"C": [0.01, 0.1, 0.5, 1.0, 5.0, 10.0],
                           "solver": ["lbfgs", "liblinear"],
                           "class_weight": [None, "balanced"]},
    "GradientBoosting": {"n_estimators": [80, 150, 250], "max_depth": [3, 4, 5, 6],
                          "learning_rate": [0.03, 0.05, 0.08, 0.10],
                          "subsample": [0.8, 0.9, 1.0], "min_samples_leaf": [1, 3, 5]},
    "RandomForest": {"n_estimators": [100, 200, 300], "max_depth": [4, 6, 8, None],
                      "min_samples_split": [2, 5, 10], "class_weight": [None, "balanced"]},
    "XGBoost": {"n_estimators": [100, 200, 300], "max_depth": [3, 4, 5, 6],
                 "learning_rate": [0.03, 0.05, 0.08, 0.10],
                 "subsample": [0.8, 0.9, 1.0], "colsample_bytree": [0.8, 0.9, 1.0]},
}




LOGO_CANDIDATES = ["file_000000005cb4824697f509df31f2168a.png",
                    "logo.png", "assets/logo.png", "static/logo.png"]




ASSET_PROFILES = {
    "forex": {"atr_period": 14, "rsi_period": 14, "rsi_ob": 70, "rsi_os": 30,
              "bb_period": 20, "bb_std": 2.0, "atr_sl": 1.50, "atr_trail": 1.10,
              "swing_order": 3, "structure_lookback": 120,
              "confidence_threshold": 72, "confirmation_threshold": 65},
    "gold":  {"atr_period": 14, "rsi_period": 14, "rsi_ob": 80, "rsi_os": 20,
              "bb_period": 20, "bb_std": 2.2, "atr_sl": 1.80, "atr_trail": 1.30,
              "swing_order": 3, "structure_lookback": 175,
              "confidence_threshold": 74, "confirmation_threshold": 67},
    "crypto": {"atr_period": 14, "rsi_period": 14, "rsi_ob": 80, "rsi_os": 20,
               "bb_period": 50, "bb_std": 2.3, "atr_sl": 2.00, "atr_trail": 1.50,
               "swing_order": 4, "structure_lookback": 250,
               "confidence_threshold": 76, "confirmation_threshold": 70}}




PAIRS = {
    "XAU/USD (Gold)": "GC=F", "XAG/USD (Silver)": "SI=F",
    "DXY (Dollar Index)": "DX-Y.NYB", "EUR/USD": "EURUSD=X",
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
    "DX-Y.NYB": ["DX=F", "DX-Y.NYB", "UUP"],
    "BTC-USD": ["BTC-USD", "BTC=F"], "ETH-USD": ["ETH-USD", "ETH=F"],
    "EURUSD=X": ["EURUSD=X", "EUR=F"], "GBPUSD=X": ["GBPUSD=X", "GBP=F"],
    "USDJPY=X": ["USDJPY=X", "JPY=F"], "AUDUSD=X": ["AUDUSD=X", "AUD=F"],
    "USDCAD=X": ["USDCAD=X", "CAD=F"], "USDCHF=X": ["USDCHF=X", "CHF=F"],
    "NZDUSD=X": ["NZDUSD=X", "NZD=F"], "^VIX": ["^VIX", "VIXY", "VXX"]}




KILL_ZONES = {"London Open": (7, 10), "NY Open": (12, 15), "London Close": (15, 17)}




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




RISK_OFF_CURRENCIES = {"USD", "JPY", "CHF"}
RISK_ON_CURRENCIES = {"AUD", "NZD", "CAD"}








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








def safe_int(v, default=0):
    """Safe integer conversion for optional settings and backtests."""
    try:
        if v is None or pd.isna(v):
            return int(default)
        return int(float(v))
    except Exception:
        return int(default)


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




def get_asset_profile(pair_name):
    name = str(pair_name).upper()
    if "XAU" in name or "GOLD" in name or "SILVER" in name or "XAG" in name: return "gold"
    if any(x in name for x in ("BTC","ETH","XRP","SOL","ADA")): return "crypto"
    return "forex"




def fmt_price(v, pair_name):
    if v is None or not np.isfinite(safe_float(v)): return "N/A"
    if asset_type_from_name(pair_name) in ("gold","crypto"):
        return f"${float(v):,.2f}"
    return f"{float(v):.5f}"




def trend_icon(state):
    if state in ("BULLISH","TREND_BULLISH"): return "🟢"
    if state in ("BEARISH","TREND_BEARISH"): return "🔴"
    if state in ("NEUTRAL","RANGE"): return "🟡"
    if state == "COMPRESSION": return "🔵"
    return "⚪"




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








def log_trade_result(result, outcome):
    st.session_state.trade_journal.append({
        "time": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "pair": st.session_state.get("selected_pair", "?"),
        "direction": result.get("signal", "?"),
        "grade": result.get("trade_grade", "?"),
        "confidence": round(result.get("confidence", 0), 1),
        "outcome": outcome})








def is_market_open(pair_name):
    now = datetime.now(timezone.utc)
    if asset_type_from_name(pair_name) == "crypto": return True, "Crypto 24/7"
    wd = now.weekday(); h = now.hour
    if wd == 4 and h >= 21: return False, "🚫 السوق مغلق (الجمعة مساءً)"
    if wd == 5: return False, "🚫 السوق مغلق (السبت)"
    if wd == 6 and h < 22: return False, "🚫 السوق لم يفتح بعد (الأحد)"
    return True, "✅ السوق مفتوح"




def get_current_session_info():
    now = datetime.now(timezone.utc); h = now.hour; m = now.minute
    sessions = {"Asian": (0,7,"🌏","طوكيو/سيدني"), "London": (7,12,"🇬🇧","لندن"),
                "Overlap": (12,16,"🔥","London/NY Overlap"), "NY": (16,21,"🇺🇸","نيويورك"),
                "After-Hours": (21,24,"🌙","بعد الإغلاق")}
    cur = "After-Hours"; ic = "🌙"; dsc = "بعد الإغلاق"
    for name, (s,e,i,d) in sessions.items():
        if s <= h < e: cur = name; ic = i; dsc = d; break
    kz = "خارج Kill Zones"
    for n, (s,e) in KILL_ZONES.items():
        if s <= h < e: kz = f"داخل {n} ✅"; break
    return {"session": cur, "icon": ic, "desc": dsc,
            "time_utc": f"{h:02d}:{m:02d} UTC", "kill_zone": kz, "hour": h}




def get_market_status_info(symbol, pair_name):
    try:
        df = get_historical_data(symbol, "3mo", "4h")
        if df is None or len(df) < 60: return None
        x = build_features(df, profile_for(pair_name))
        last = x.iloc[-1]
        regime, _ = detect_regime(x)
        _, vol_msg, vol_label = volatility_regime_filter(x)
        atr_s = x["atr"].dropna()
        atr_now = safe_float(atr_s.iloc[-1], 0)
        atr_mean = safe_float(atr_s.rolling(100).mean().iloc[-1], 0)
        atr_ratio = atr_now / atr_mean if atr_mean > 0 else 1.0
        struct_state = structure_state(x)["state"]
        e20 = safe_float(last.get("ema20")); e50 = safe_float(last.get("ema50"))
        e200 = safe_float(last.get("ema200"))
        if e20 > e50 > e200: ta = "متراصف صاعد"; ti = "🟢"
        elif e20 < e50 < e200: ta = "متراصف هابط"; ti = "🔴"
        elif e20 > e50: ta = "صاعد قصير المدى"; ti = "🟡"
        else: ta = "هابط قصير المدى"; ti = "🟡"
        if atr_ratio > 1.5: vs = "مرتفع"; vi = "🔥"
        elif atr_ratio < 0.7: vs = "منخفض"; vi = "😴"
        else: vs = "طبيعي"; vi = "🌊"
        if regime in ("TREND_BULLISH","TREND_BEARISH") and vol_label in ("NORMAL","HIGH"):
            ov = "مواتٍ ✅"; oi = "✅"
        elif regime == "RANGE": ov = "تذبذب ⚠️"; oi = "⚠️"
        elif regime == "COMPRESSION": ov = "انضغاط 🔵"; oi = "🔵"
        elif vol_label == "CHAOS": ov = "تقلب مفرط 🛑"; oi = "🛑"
        else: ov = "غير واضح ⚪"; oi = "⚪"
        return {"regime": regime, "vol_state": vs, "vol_icon": vi,
                "atr_ratio": atr_ratio, "structure": struct_state,
                "trend_align": ta, "trend_icon": ti, "overall": ov, "overall_icon": oi}
    except Exception: return None




def get_todays_events(events, pair_name):
    if not events: return []
    now = datetime.now(timezone.utc); today = now.strftime("%Y-%m-%d")
    base, quote = parse_pair_currencies(pair_name)
    curs = {base, quote} if base and quote else {"USD"}
    cmap = {"US":"USD","EU":"EUR","GB":"GBP","JP":"JPY","CH":"CHF",
            "AU":"AUD","NZ":"NZD","CA":"CAD"}
    out = []
    for e in events:
        try:
            if not str(e.get("date","")).startswith(today): continue
            c = str(e.get("country","")).strip().upper()
            if cmap.get(c, c) not in curs: continue
            out.append({"time": str(e.get("time","")), "country": c,
                        "event": str(e.get("event","")),
                        "impact": str(e.get("impact","")).strip().lower()})
        except Exception: continue
    out.sort(key=lambda x: x.get("time",""))
    return out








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
    mp = {"GC=F":"XAU/USD","SI=F":"XAG/USD","DX-Y.NYB":"DXY","EURUSD=X":"EUR/USD",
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
        strength[ccy] = float(np.mean(ch)) if ch else 0.0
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




@st.cache_data(ttl=300, show_spinner=False)
def get_risk_sentiment():
    vd = get_historical_data("^VIX", "3mo", "1d")
    if vd is None or len(vd) < 5:
        return {"vix": None, "vix_state": "UNKNOWN", "risk_mode": "NEUTRAL",
                "bias_impact": 0.0, "msg": "VIX غير متاح"}
    vn = float(vd["close"].iloc[-1])
    va = float(vd["close"].rolling(20).mean().iloc[-1]) if len(vd) >= 20 else vn
    vc = (vn - va) / va * 100 if va > 0 else 0
    if vn > 25: vs = "HIGH FEAR"
    elif vn > 20: vs = "ELEVATED"
    elif vn < 14: vs = "COMPLACENT"
    else: vs = "NORMAL"
    if vn > 25 or vc > 15: rm = "RISK-OFF"; bi = -1.0
    elif vn < 15 and vc < -5: rm = "RISK-ON"; bi = 1.0
    else: rm = "NEUTRAL"; bi = 0.0
    return {"vix": vn, "vix_avg": va, "vix_change": vc, "vix_state": vs,
            "risk_mode": rm, "bias_impact": bi,
            "msg": f"VIX {vn:.2f} ({vs}) · {rm}"}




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








def estimate_retail_sentiment(df, profile):
    if df is None or len(df) < 50:
        return {"long_pct": 50, "short_pct": 50, "bias": "NEUTRAL",
                "contrarian": "NEUTRAL", "strength": 0, "msg": "بيانات غير كافية"}
    last = df.iloc[-1]
    ls = 50.0
    rsi = safe_float(last.get("rsi"), 50)
    if rsi >= 70: ls += 20
    elif rsi >= 60: ls += 10
    elif rsi <= 30: ls -= 20
    elif rsi <= 40: ls -= 10
    e200 = safe_float(last.get("ema200"), 0)
    p = safe_float(last.get("close"), 0)
    atr = safe_float(last.get("atr"), 1)
    if e200 > 0 and atr > 0:
        d = (p - e200) / atr
        if d > 3: ls += 15
        elif d > 1.5: ls += 8
        elif d < -3: ls -= 15
        elif d < -1.5: ls -= 8
    if len(df) >= 5:
        up = (df["close"].iloc[-5:].diff() > 0).sum()
        ls += (up - 2.5) * 3
    st_obj = structure_state(df)
    if st_obj["bullish"]: ls += 8
    elif st_obj["bearish"]: ls -= 8
    ls = clamp(ls, 5, 95); ss = 100 - ls
    if ls >= SENTIMENT_EXTREME_LONG: bias = "EXTREME_LONG"; ct = "SELL"; stv = ls - SENTIMENT_EXTREME_LONG
    elif ls <= SENTIMENT_EXTREME_SHORT: bias = "EXTREME_SHORT"; ct = "BUY"; stv = SENTIMENT_EXTREME_SHORT - ls
    elif ls >= 60: bias = "CROWD_LONG"; ct = "SELL"; stv = ls - 60
    elif ls <= 40: bias = "CROWD_SHORT"; ct = "BUY"; stv = 40 - ls
    else: bias = "NEUTRAL"; ct = "NEUTRAL"; stv = 0
    return {"long_pct": ls, "short_pct": ss, "bias": bias,
            "contrarian": ct, "strength": stv,
            "msg": f"Retail: {ls:.0f}% Long · Contrarian → {ct}"}




def get_sentiment_bias_for_signal(sentiment, signal):
    if sentiment is None or signal not in ("BUY","SELL"): return 0.0, ""
    bias = sentiment.get("bias","NEUTRAL"); stv = sentiment.get("strength", 0)
    if bias in ("EXTREME_LONG","CROWD_LONG") and signal == "SELL":
        return min(stv * 0.5, 15), "✅ Sentiment يدعم SELL"
    elif bias in ("EXTREME_SHORT","CROWD_SHORT") and signal == "BUY":
        return min(stv * 0.5, 15), "✅ Sentiment يدعم BUY"
    elif bias in ("EXTREME_LONG","CROWD_LONG") and signal == "BUY":
        return -min(stv * 0.3, 10), "⚠️ Sentiment ضد BUY"
    elif bias in ("EXTREME_SHORT","CROWD_SHORT") and signal == "SELL":
        return -min(stv * 0.3, 10), "⚠️ Sentiment ضد SELL"
    return 0.0, ""








def monte_carlo_simulation(trades_r, n_sims=1000, n_trades=None):
    if not trades_r or len(trades_r) < 5: return None
    if n_trades is None: n_trades = len(trades_r)
    rng = np.random.default_rng(42)
    fe = np.zeros(n_sims); md = np.zeros(n_sims)
    for i in range(n_sims):
        s = rng.choice(trades_r, size=n_trades, replace=True)
        ec = np.cumsum(s); pk = np.maximum.accumulate(ec); dd = pk - ec
        fe[i] = ec[-1]; md[i] = dd.max() if len(dd) > 0 else 0
    return {"mean_final": float(np.mean(fe)), "median_final": float(np.median(fe)),
            "p5_final": float(np.percentile(fe, 5)), "p95_final": float(np.percentile(fe, 95)),
            "prob_profit": float((fe > 0).mean() * 100),
            "mean_dd": float(np.mean(md)), "p95_dd": float(np.percentile(md, 95)),
            "worst_dd": float(np.max(md)), "n_sims": n_sims, "n_trades": n_trades}








def extract_ml_features(result, direction):
    pillars = result.get("pillars", {}); dp = pillars.get(direction, {})
    df = result.get("df")
    rm = {"RANGE":0, "TREND_BULLISH":1, "TREND_BEARISH":2, "COMPRESSION":3, "UNKNOWN":0}
    regime = result.get("regime", "RANGE")
    try:
        si = get_current_session_info()
        sm = {"Asian":0, "London":1, "Overlap":2, "NY":3, "After-Hours":4}
        se = sm.get(si["session"], 0)
    except Exception: se = 0
    mtf = result.get("mtf_bias","NEUTRAL")
    m_match = 1 if ((direction == "BUY" and mtf == "BULLISH") or
                    (direction == "SELL" and mtf == "BEARISH")) else 0
    wk = result.get("weekly_bias","NEUTRAL")
    w_match = 1 if ((direction == "BUY" and wk == "BULLISH") or
                    (direction == "SELL" and wk == "BEARISH")) else 0
    htf_m = 0; sess_m = 0
    flt = result.get("filter_results", {})
    if "HTF Zone" in flt:
        z = flt["HTF Zone"].get("zone", "UNKNOWN")
        htf_m = 1 if z in ("DISCOUNT","PREMIUM","MID") else 0
    if "Session" in flt: sess_m = 1 if flt["Session"].get("pass", True) else 0
    ed=0.0; ar=1.0; bp=50.0; vd=0.0; rv=50.0; mh=0.0
    br=0.5; wr=1.0; cb=0; csb=50; vr=1.0
    if df is not None and len(df) >= 200:
        try:
            last = df.iloc[-1]; p = safe_float(last.get("close"),0)
            e200 = safe_float(last.get("ema200"),0); atr = safe_float(last.get("atr"),1)
            if e200 > 0 and atr > 0: ed = (p - e200) / atr
            a_s = df["atr"].dropna()
            if len(a_s) >= 100:
                am = a_s.rolling(100).mean().iloc[-1]
                if am > 0: ar = atr / am
            bu = safe_float(last.get("bb_upper"),0); bl = safe_float(last.get("bb_lower"),0)
            if bu > bl > 0: bp = (p - bl) / (bu - bl) * 100
            vw = safe_float(last.get("vwap"),0)
            if vw > 0: vd = (p - vw) / vw * 100
            rv = safe_float(last.get("rsi"),50)
            mh_v = safe_float(last.get("macd_histogram"),0)
            if atr > 0: mh = mh_v / atr
            body = abs(float(last["close"]) - float(last["open"]))
            rng = max(float(last["high"]) - float(last["low"]), 1e-9)
            br = body / rng
            uw = float(last["high"]) - max(float(last["close"]), float(last["open"]))
            lw = min(float(last["close"]), float(last["open"])) - float(last["low"])
            wr = (uw + 0.001) / (lw + 0.001)
            dsg = 1 if float(last["close"]) > float(last["open"]) else -1
            cb = 0
            for k in range(1, min(11, len(df))):
                c = float(df["close"].iloc[-k]); o = float(df["open"].iloc[-k])
                s = 1 if c > o else -1
                if s == dsg: cb += 1
                else: break
            if "bos_bullish" in df.columns and "bos_bearish" in df.columns:
                ba = (df["bos_bullish"] | df["bos_bearish"])
                bi = ba[ba].index
                if len(bi) > 0:
                    csb = len(df) - 1 - df.index.get_loc(bi[-1])
            va = df["volume"].rolling(20).mean().iloc[-1]
            if va > 0: vr = float(last["volume"]) / va
        except Exception: pass
    div = result.get("divergence"); dfg = 0
    if div == "BULLISH" and direction == "BUY": dfg = 1
    elif div == "BEARISH" and direction == "SELL": dfg = 1
    elif div in ("BULLISH","BEARISH"): dfg = -1
    bn, qn = parse_pair_currencies(result.get("pair_name",""))
    ccs = st.session_state.get("_ccy_strength_cache", {})
    bs = ccs.get(bn, 0) if isinstance(ccs, dict) else 0
    qs = ccs.get(qn, 0) if isinstance(ccs, dict) else 0
    cd = bs - qs; rd = result.get("rate_diff", 0.0)
    return [float(dp.get("structure",0)), float(dp.get("trend",0)),
            float(dp.get("momentum",0)), float(dp.get("volume",0)),
            float(dp.get("context",0)), float(result.get("mtf_conf",50)),
            float(result.get("confirmation_score",0)),
            float(result.get("raw_confidence",0)), float(rm.get(regime,0)),
            float(se), float(m_match), float(w_match), float(htf_m), float(sess_m),
            float(result.get("fund_buy",0)), float(result.get("fund_sell",0)),
            float(cd), float(rd), float(ed), float(ar), float(bp), float(vd),
            float(rv), float(mh), float(br), float(wr), float(cb),
            float(csb), float(dfg), float(vr)]




def tune_model(model_name, model, param_grid, X, y, mode="randomized",
               n_iter=20, cv_folds=5):
    try:
        cv = StratifiedKFold(n_splits=cv_folds, shuffle=True, random_state=42)
    except Exception: cv = cv_folds
    try:
        if mode == "grid":
            tuner = GridSearchCV(estimator=model, param_grid=param_grid, cv=cv,
                scoring=TUNING_SCORING, n_jobs=TUNING_N_JOBS, verbose=0, refit=True)
        else:
            tuner = RandomizedSearchCV(estimator=model, param_distributions=param_grid,
                n_iter=n_iter, cv=cv, scoring=TUNING_SCORING,
                n_jobs=TUNING_N_JOBS, verbose=0, random_state=42, refit=True)
        tuner.fit(X, y)
        return tuner.best_estimator_, tuner.best_params_, float(tuner.best_score_)
    except Exception:
        return model, {}, 0.0




def train_ml_model(trades_data, use_tuning=False, tuning_mode="randomized",
                   tuning_n_iter=20):
    if not SKLEARN_AVAILABLE:
        return {"error": "sklearn غير مثبت"}
    if len(trades_data) < ML_MIN_TRADES:
        return {"error": f"بيانات غير كافية ({len(trades_data)}/{ML_MIN_TRADES})"}
    X = np.array([t["features"] for t in trades_data], dtype=float)
    y = np.array([t["label"] for t in trades_data], dtype=int)
    if len(np.unique(y)) < 2: return {"error": "كل الصفقات من نفس الفئة"}
    X = np.nan_to_num(X, nan=0.0, posinf=0.0, neginf=0.0)
    scaler = StandardScaler(); X_scaled = scaler.fit_transform(X)
    try:
        X_train, X_test, y_train, y_test = train_test_split(X_scaled, y,
            test_size=ML_TEST_SIZE, random_state=42, stratify=y)
        X_train_raw, X_test_raw, _, _ = train_test_split(X, y,
            test_size=ML_TEST_SIZE, random_state=42, stratify=y)
    except Exception:
        X_train = X_test = X_scaled; X_train_raw = X_test_raw = X
        y_train = y_test = y
    res = {}; trep = {}




    try:
        lr = LogisticRegression(max_iter=1000, random_state=42)
        if use_tuning:
            lr, bp, bcv = tune_model("LogisticRegression", lr,
                PARAM_GRIDS["LogisticRegression"], X_train, y_train,
                mode=tuning_mode, n_iter=tuning_n_iter)
            trep["LogisticRegression"] = {"best_params": bp, "best_cv_score": bcv}
        lr.fit(X_train, y_train)
        yp = lr.predict(X_test); ypr = lr.predict_proba(X_test)[:,1]
        auc = float(roc_auc_score(y_test, ypr)) if len(np.unique(y_test)) > 1 else 0.5
        res["LogisticRegression"] = {"model": lr, "scaler": scaler, "auc": auc,
            "accuracy": float(accuracy_score(y_test, yp)),
            "f1": float(f1_score(y_test, yp, zero_division=0)),
            "precision": float(precision_score(y_test, yp, zero_division=0)),
            "recall": float(recall_score(y_test, yp, zero_division=0)),
            "logloss": float(log_loss(y_test, ypr)),
            "confusion": confusion_matrix(y_test, yp).tolist(),
            "coefficients": dict(zip(ML_FEATURE_NAMES, lr.coef_[0].tolist())),
            "needs_scaling": True}
    except Exception as e: res["LogisticRegression"] = {"error": str(e)}




    try:
        gb = GradientBoostingClassifier(random_state=42)
        if use_tuning:
            gb, bp, bcv = tune_model("GradientBoosting", gb,
                PARAM_GRIDS["GradientBoosting"], X_train_raw, y_train,
                mode=tuning_mode, n_iter=tuning_n_iter)
            trep["GradientBoosting"] = {"best_params": bp, "best_cv_score": bcv}
        else:
            gb = GradientBoostingClassifier(n_estimators=150, max_depth=4,
                                            learning_rate=0.05, random_state=42)
        gb.fit(X_train_raw, y_train)
        yp = gb.predict(X_test_raw); ypr = gb.predict_proba(X_test_raw)[:,1]
        auc = float(roc_auc_score(y_test, ypr)) if len(np.unique(y_test)) > 1 else 0.5
        res["GradientBoosting"] = {"model": gb, "scaler": None, "auc": auc,
            "accuracy": float(accuracy_score(y_test, yp)),
            "f1": float(f1_score(y_test, yp, zero_division=0)),
            "precision": float(precision_score(y_test, yp, zero_division=0)),
            "recall": float(recall_score(y_test, yp, zero_division=0)),
            "logloss": float(log_loss(y_test, ypr)),
            "confusion": confusion_matrix(y_test, yp).tolist(),
            "importance": dict(zip(ML_FEATURE_NAMES, gb.feature_importances_.tolist())),
            "needs_scaling": False}
    except Exception as e: res["GradientBoosting"] = {"error": str(e)}




    try:
        rf = RandomForestClassifier(random_state=42, n_jobs=-1)
        if use_tuning:
            rf, bp, bcv = tune_model("RandomForest", rf,
                PARAM_GRIDS["RandomForest"], X_train_raw, y_train,
                mode=tuning_mode, n_iter=tuning_n_iter)
            trep["RandomForest"] = {"best_params": bp, "best_cv_score": bcv}
        else:
            rf = RandomForestClassifier(n_estimators=200, max_depth=6,
                                        random_state=42, n_jobs=-1)
        rf.fit(X_train_raw, y_train)
        yp = rf.predict(X_test_raw); ypr = rf.predict_proba(X_test_raw)[:,1]
        auc = float(roc_auc_score(y_test, ypr)) if len(np.unique(y_test)) > 1 else 0.5
        res["RandomForest"] = {"model": rf, "scaler": None, "auc": auc,
            "accuracy": float(accuracy_score(y_test, yp)),
            "f1": float(f1_score(y_test, yp, zero_division=0)),
            "precision": float(precision_score(y_test, yp, zero_division=0)),
            "recall": float(recall_score(y_test, yp, zero_division=0)),
            "logloss": float(log_loss(y_test, ypr)),
            "confusion": confusion_matrix(y_test, yp).tolist(),
            "importance": dict(zip(ML_FEATURE_NAMES, rf.feature_importances_.tolist())),
            "needs_scaling": False}
    except Exception as e: res["RandomForest"] = {"error": str(e)}




    if XGBOOST_AVAILABLE:
        try:
            xm = xgb.XGBClassifier(random_state=42, use_label_encoder=False,
                                    eval_metric="logloss", verbosity=0)
            if use_tuning:
                xm, bp, bcv = tune_model("XGBoost", xm, PARAM_GRIDS["XGBoost"],
                    X_train_raw, y_train, mode=tuning_mode, n_iter=tuning_n_iter)
                trep["XGBoost"] = {"best_params": bp, "best_cv_score": bcv}
            else:
                xm = xgb.XGBClassifier(n_estimators=200, max_depth=4,
                    learning_rate=0.05, random_state=42,
                    use_label_encoder=False, eval_metric="logloss", verbosity=0)
            xm.fit(X_train_raw, y_train)
            yp = xm.predict(X_test_raw); ypr = xm.predict_proba(X_test_raw)[:,1]
            auc = float(roc_auc_score(y_test, ypr)) if len(np.unique(y_test)) > 1 else 0.5
            res["XGBoost"] = {"model": xm, "scaler": None, "auc": auc,
                "accuracy": float(accuracy_score(y_test, yp)),
                "f1": float(f1_score(y_test, yp, zero_division=0)),
                "precision": float(precision_score(y_test, yp, zero_division=0)),
                "recall": float(recall_score(y_test, yp, zero_division=0)),
                "logloss": float(log_loss(y_test, ypr)),
                "confusion": confusion_matrix(y_test, yp).tolist(),
                "importance": dict(zip(ML_FEATURE_NAMES, xm.feature_importances_.tolist())),
                "needs_scaling": False}
        except Exception as e: res["XGBoost"] = {"error": str(e)}




    valid = {k: v for k, v in res.items() if "auc" in v}
    if not valid: return {"error": "كل النماذج فشلت"}
    best_name = max(valid.keys(), key=lambda k: valid[k]["auc"])
    best = valid[best_name]
    fs = None
    if "importance" in best:
        imp = best["importance"]; ti = sum(imp.values()) or 1.0
        kept = [n for n, i in imp.items() if i/ti >= ML_FEATURE_SELECTION_THRESHOLD]
        dropped = [n for n in imp.keys() if n not in kept]
        fs = {"kept": kept, "dropped": dropped, "kept_count": len(kept),
              "dropped_count": len(dropped)}
    if "coefficients" in best:
        cd = best["coefficients"]; id_ = {k: abs(v) for k, v in cd.items()}
    elif "importance" in best:
        cd = best["importance"]; id_ = best["importance"]
    else: cd = {}; id_ = {}
    iss = dict(sorted(id_.items(), key=lambda x: x[1], reverse=True))
    ta = sum(iss.values()) or 1.0
    cw = {k: round(v/ta*100, 2) for k, v in iss.items()}
    return {"model": best["model"], "scaler": best.get("scaler"),
            "needs_scaling": best.get("needs_scaling", False),
            "model_name": best_name, "auc": best["auc"],
            "accuracy": best["accuracy"], "f1": best["f1"],
            "precision": best["precision"], "recall": best["recall"],
            "logloss": best["logloss"], "confusion_matrix": best["confusion"],
            "coefficients": cd, "importance": iss, "calibrated_weights": cw,
            "all_models": {k: {"auc": v.get("auc",0),
                               "accuracy": v.get("accuracy",0),
                               "f1": v.get("f1",0),
                               "error": v.get("error")} for k, v in res.items()},
            "feature_selection": fs, "tuning_report": trep, "tuned": use_tuning,
            "n_train": len(X_train), "n_test": len(X_test),
            "n_total": len(trades_data), "n_features": len(ML_FEATURE_NAMES),
            "trained_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")}




def predict_win_probability(ml_pack, result, direction):
    if not ml_pack or "model" not in ml_pack: return None
    try:
        feats = extract_ml_features(result, direction)
        X = np.array([feats], dtype=float)
        X = np.nan_to_num(X, nan=0.0, posinf=0.0, neginf=0.0)
        if ml_pack.get("needs_scaling") and ml_pack.get("scaler") is not None:
            X = ml_pack["scaler"].transform(X)
        return float(ml_pack["model"].predict_proba(X)[0, 1])
    except Exception: return None




def ml_adjusted_confidence(result, direction, ml_pack):
    if ml_pack is None or "model" not in ml_pack:
        return result.get("confidence", 0), None, "no_model"
    prob = predict_win_probability(ml_pack, result, direction)
    if prob is None: return result.get("confidence", 0), None, "predict_failed"
    fc = result.get("confidence", 50); auc = ml_pack.get("auc", 0.5)
    if auc >= 0.75: mw = 0.75
    elif auc >= 0.70: mw = 0.65
    elif auc >= 0.65: mw = 0.55
    elif auc >= 0.60: mw = 0.45
    elif auc >= 0.55: mw = 0.30
    else: mw = 0.15
    return clamp(mw * (prob * 100) + (1 - mw) * fc, 0, 99), prob, "applied"








def calc_rsi(series, period=14):
    d = series.diff(); g = d.clip(lower=0); l = -d.clip(upper=0)
    ag = g.ewm(alpha=1/period, adjust=False, min_periods=period).mean()
    al = l.ewm(alpha=1/period, adjust=False, min_periods=period).mean()
    rs = ag / al.replace(0, np.nan)
    r = 100 - (100/(1+rs))
    r = r.where(al > 0, 100.0); r = r.where(ag > 0, 0.0)
    return r.fillna(50).clip(0, 100)




def calc_atr(df, period=14):
    pc = df["close"].shift(1)
    tr = pd.concat([df["high"]-df["low"], (df["high"]-pc).abs(),
                    (df["low"]-pc).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1/period, adjust=False, min_periods=period).mean()




def calc_macd(s, f=12, sl=26, sig=9):
    ef = s.ewm(span=f, adjust=False).mean(); es = s.ewm(span=sl, adjust=False).mean()
    m = ef - es; sg = m.ewm(span=sig, adjust=False).mean()
    return m, sg, m - sg




def calc_bollinger(s, p=20, std=2.0):
    m = s.rolling(p).mean(); d = s.rolling(p).std()
    return m + std*d, m, m - std*d




def calc_chaikin(df, period=21):
    hl = (df["high"]-df["low"]).replace(0, np.nan)
    mult = ((df["close"]-df["low"]) - (df["high"]-df["close"])) / hl
    mv = mult.fillna(0) * df["volume"]
    return (mv.rolling(period).sum() /
            df["volume"].rolling(period).sum().replace(0, np.nan)).fillna(0)




def calc_rolling_vwap(df, period=20):
    tp = (df["high"]+df["low"]+df["close"])/3
    v = df["volume"].clip(lower=0); pv = tp*v
    cpv = pv.rolling(period, min_periods=period).sum()
    cv = v.rolling(period, min_periods=period).sum()
    vw = cpv / cv.replace(0, np.nan)
    fb = tp.rolling(period, min_periods=period).mean()
    return vw.fillna(fb)




def calc_session_vwap(df):
    w = df.copy()
    if w.index.tz is None: dt = w.index.normalize()
    else: dt = w.index.tz_convert("UTC").normalize()
    tp = (w["high"]+w["low"]+w["close"])/3
    pv = tp * w["volume"].clip(lower=0)
    cpv = pv.groupby(dt).cumsum(); cv = w["volume"].clip(lower=0).groupby(dt).cumsum()
    vw = cpv / cv.replace(0, np.nan)
    fb = tp.groupby(dt).expanding().mean().reset_index(level=0, drop=True)
    return vw.fillna(fb)








# ═══════════════════════════════════════════════════════════
# SWING DETECTION (real swing prices)
# ═══════════════════════════════════════════════════════════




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








def get_last_two_swings(df, kind="high"):
    c = "swing_high" if kind == "high" else "swing_low"
    pc = "swing_high_price" if kind == "high" else "swing_low_price"
    if c not in df.columns: return None
    p = df.index[df[c]].tolist()
    if len(p) < 2: return None
    if pc in df.columns:
        v = df.loc[p, pc].fillna(
            df.loc[p, "high" if kind == "high" else "low"]).tolist()
    else:
        v = df.loc[p, "high" if kind == "high" else "low"].tolist()
    return [(p[-2], float(v[-2])), (p[-1], float(v[-1]))]








def structure_state(df):
    h = get_last_two_swings(df, "high"); l = get_last_two_swings(df, "low")
    bu = False; be = False; s = "RANGE"
    if h and l:
        hh = h[-1][1] > h[-2][1]; hl = l[-1][1] > l[-2][1]
        lh = h[-1][1] < h[-2][1]; ll = l[-1][1] < l[-2][1]
        if hh and hl: bu = True; s = "BULLISH"
        elif lh and ll: be = True; s = "BEARISH"
    return {"state": s, "bullish": bu, "bearish": be, "highs": h, "lows": l}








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








def detect_liquidity_sweeps(df, tol_atr=0.10):
    out = df.copy(); t = out["atr"] * tol_atr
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
    strong = body >= 1.20 * out["atr"]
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








def candle_confirmation(df, direction):
    if len(df) < 3: return False
    l = df.iloc[-1]
    b = abs(l["close"] - l["open"]); rng = max(l["high"] - l["low"], 1e-12)
    if direction == "BUY":
        return bool(l["close"] > l["open"] and (l["close"]-l["low"])/rng >= 0.60 and b/rng >= 0.35)
    return bool(l["close"] < l["open"] and (l["high"]-l["close"])/rng >= 0.60 and b/rng >= 0.35)








def detect_divergence(df):
    if len(df) < 30: return None
    w = find_confirmed_swings(df, 3)
    lo = w.index[w["swing_low"]].tolist(); hi = w.index[w["swing_high"]].tolist()
    if len(lo) >= 2:
        p1, p2 = lo[-2], lo[-1]
        lp1 = safe_float(w.loc[p1, "swing_low_price"],
                          safe_float(w.loc[p1, "low"]))
        lp2 = safe_float(w.loc[p2, "swing_low_price"],
                          safe_float(w.loc[p2, "low"]))
        if (np.isfinite(lp1) and np.isfinite(lp2)
            and lp2 < lp1 and w.loc[p2,"rsi"] > w.loc[p1,"rsi"]):
            return "BULLISH"
    if len(hi) >= 2:
        p1, p2 = hi[-2], hi[-1]
        hp1 = safe_float(w.loc[p1, "swing_high_price"],
                          safe_float(w.loc[p1, "high"]))
        hp2 = safe_float(w.loc[p2, "swing_high_price"],
                          safe_float(w.loc[p2, "high"]))
        if (np.isfinite(hp1) and np.isfinite(hp2)
            and hp2 > hp1 and w.loc[p2,"rsi"] < w.loc[p1,"rsi"]):
            return "BEARISH"
    return None








def smc_quality(df):
    if df is None or len(df) < 5: return 0.0, []
    l = df.iloc[-1]; sc = 0.0; rr = []
    checks = [("bos_bullish","bos_bearish",20,"BOS"), ("mss_bullish","mss_bearish",20,"MSS"),
              ("liquidity_sweep_bullish","liquidity_sweep_bearish",20,"Liquidity"),
              ("order_block_bullish","order_block_bearish",15,"OB"),
              ("fvg_bullish","fvg_bearish",10,"FVG"),
              ("in_discount","in_premium",15,"Prem/Disc")]
    for a, b, pts, lab in checks:
        if safe_bool(l.get(a)) or safe_bool(l.get(b)): sc += pts; rr.append(lab)
    return min(sc, 100.0), rr








def build_features(df, profile, use_rvwap=True):
    out = df.copy()
    out["ema20"] = out["close"].ewm(span=20, adjust=False).mean()
    out["ema50"] = out["close"].ewm(span=50, adjust=False).mean()
    out["ema200"] = out["close"].ewm(span=200, adjust=False).mean()
    out["rsi"] = calc_rsi(out["close"], profile["rsi_period"])
    out["atr"] = calc_atr(out, profile["atr_period"])
    out["macd"], out["macd_signal"], out["macd_histogram"] = calc_macd(out["close"])
    out["bb_upper"], out["bb_mid"], out["bb_lower"] = calc_bollinger(
        out["close"], profile["bb_period"], profile["bb_std"])
    out["chaikin_mf"] = calc_chaikin(out, 21)
    try: bh = (out.index[-1] - out.index[-2]).total_seconds()/3600
    except Exception: bh = 4.0
    if use_rvwap and bh >= 3.5:
        out["vwap"] = calc_rolling_vwap(out, 20); out["vwap_type"] = "rolling"
    else:
        out["vwap"] = calc_session_vwap(out); out["vwap_type"] = "session"
    out = analyze_smc(out, profile)
    return out




def timeframe_bias(df, pair_name=None):
    """Directional bias from market structure/SMC only; no RSI, MACD or EMA votes."""
    if df is None or len(df) < 40:
        return "NEUTRAL", 0
    try:
        x = build_features(df, profile_for(pair_name or ""))
        l = x.iloc[-1]
        stx = structure_state(x)
        bu = be = 0.0
        if stx.get("bullish"): bu += 3.0
        if stx.get("bearish"): be += 3.0
        if safe_bool(l.get("bos_bullish")) or safe_bool(l.get("mss_bullish")): bu += 2.0
        if safe_bool(l.get("bos_bearish")) or safe_bool(l.get("mss_bearish")): be += 2.0
        if safe_bool(l.get("sweep_low")) or safe_bool(l.get("ssl_sweep")): bu += 1.5
        if safe_bool(l.get("sweep_high")) or safe_bool(l.get("bsl_sweep")): be += 1.5
        if safe_bool(l.get("displacement_bullish")): bu += 1.5
        if safe_bool(l.get("displacement_bearish")): be += 1.5
        if bu >= be + 1.0:
            return "BULLISH", int(round(min(10, 10 * bu / max(bu + be, 1))))
        if be >= bu + 1.0:
            return "BEARISH", int(round(min(10, 10 * be / max(bu + be, 1))))
    except Exception:
        pass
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


def evaluate_volume_profile_confluence(profile, direction, price, atr=None):
    """Check whether the current price is interacting with a meaningful value-area level."""
    if not profile or not profile.get("available") or direction not in ("BUY", "SELL"):
        return False, "Volume Profile غير متاح أو بيانات الحجم غير كافية"
    poc, vah, val = (safe_float(profile.get(k), np.nan) for k in ("poc", "vah", "val"))
    price = safe_float(price, np.nan); atr = safe_float(atr, np.nan)
    if not all(np.isfinite(x) for x in (poc, vah, val, price)):
        return False, "مستويات Volume Profile غير صالحة"
    tolerance = max((0.35 * atr if np.isfinite(atr) and atr > 0 else 0), abs(price) * 0.00015)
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
    # Roles: H4 = macro structure, H1 = scenario, M15 = setup, M5 = entry timing.
    fr = {"H4": ("6mo","4h",3.0), "H1": ("3mo","1h",2.5),
          "M15": ("30d","15m",1.5), "M5": ("5d","5m",0.5)}
    rs = {}; bu = be = tot = 0.0
    for n, (period, interval, weight) in fr.items():
        frame, source = get_timeframe_data_with_source(symbol, period, interval)
        bias, strength = timeframe_bias(frame, pair_name)
        details = {"bias":bias, "strength":strength, "weight":weight,
                  "source":source, "data_time":str(frame.index[-1]) if frame is not None and len(frame) else "—",
                  "price":None, "rsi":None, "macd_state":"—", "structure":"—",
                  "bos_mss":"—", "available":bool(frame is not None and len(frame)>=30)}
        if frame is not None and len(frame)>=30:
            try:
                feat = build_features(frame, profile_for(pair_name or ""))
                last = feat.iloc[-1]
                stx = structure_state(feat)
                details.update({"price":safe_float(last.get("close")),
                    "rsi":safe_float(last.get("rsi"),50),
                    "macd_state":"Bullish" if safe_float(last.get("macd"))>safe_float(last.get("macd_signal")) else "Bearish",
                    "structure":stx.get("state","RANGE"),
                    "bos_mss":"Bullish BOS/MSS" if safe_bool(last.get("bos_bullish")) or safe_bool(last.get("mss_bullish")) else "Bearish BOS/MSS" if safe_bool(last.get("bos_bearish")) or safe_bool(last.get("mss_bearish")) else "None"})
            except Exception:
                pass
        rs[n] = details
        contribution = weight * (strength / 10.0)
        if bias == "BULLISH": bu += contribution
        elif bias == "BEARISH": be += contribution
        if details["available"]: tot += weight
    fi = ("BULLISH" if bu > be*1.20 and bu > 1.5
          else "BEARISH" if be > bu*1.20 and be > 1.5 else "NEUTRAL")
    cf = clamp(50 + abs(bu-be)/max(tot,1)*50, 50, 95)
    # Consensus counts valid directional frames only; 5M excluded from higher-level consensus.
    consensus_frames = [v for k,v in rs.items() if k!="M5" and v.get("available") and v.get("bias") in ("BULLISH","BEARISH")]
    bull_count=sum(v["bias"]=="BULLISH" for v in consensus_frames)
    bear_count=sum(v["bias"]=="BEARISH" for v in consensus_frames)
    rs["consensus"]={"frames_checked":len(consensus_frames),"bullish":bull_count,
                      "bearish":bear_count,"score":max(bull_count,bear_count),
                      "label":"Strong alignment" if max(bull_count,bear_count)>=3 and min(bull_count,bear_count)==0 else "Partial alignment" if bull_count!=bear_count else "Conflicting/neutral"}
    return fi, cf, rs


def mtf_directional_guard(direction, mtf_details, smc_setup=None, pa_result=None):
    """Block signals against aligned H4/H1/M15 structure unless reversal is confirmed.
    A liquidity sweep alone is context, not reversal confirmation.
    """
    if direction not in ("BUY", "SELL"):
        return True, "لا يوجد اتجاه مرشح"
    details = mtf_details or {}
    required = ("H4", "H1", "M15")
    available = {tf: details.get(tf, {}) for tf in required}
    missing = [tf for tf, item in available.items() if not item.get("available")]
    if missing:
        return True, "MTF DATA_PARTIAL: " + ", ".join(missing) + " — لا يتم فرض رفض بسبب بيانات ناقصة"
    opposite = "BEARISH" if direction == "BUY" else "BULLISH"
    aligned_opposite = [tf for tf, item in available.items() if item.get("bias") == opposite]
    if len(aligned_opposite) < 3:
        return True, "MTF لا يظهر تعارضًا كاملًا بين H4/H1/M15"
    smc = smc_setup or {}
    pa = pa_result or {}
    reversal_confirmed = (
        smc.get("direction") == direction
        and smc.get("state") == "ENTRY_CONFIRMED"
        and all(bool(smc.get(k)) for k in ("sweep", "displacement", "fvg", "mitigation", "rejection"))
        and pa.get("direction") == direction
    )
    if reversal_confirmed:
        return True, "استثناء انعكاس: SMC مكتمل وPrice Action يؤكد الاتجاه رغم تعارض HTF"
    names = "/".join(aligned_opposite)
    return False, (f"{direction} WAIT: اتجاه H4/H1/M15 متوافق عكس الإشارة ({names})؛ "
                   "Sweep وحده لا يثبت انعكاسًا — انتظر Displacement ثم BOS/MSS وRetest")


@st.cache_data(ttl=300, show_spinner=False)
def get_dxy_context():
    df = get_historical_data("DX-Y.NYB", "6mo", "4h")
    if df is None: return "NEUTRAL", 50.0, {}
    x = build_features(df, ASSET_PROFILES["forex"]); l = x.iloc[-1]
    bu = be = 0
    if l["close"] > l["ema50"]: bu += 1
    elif l["close"] < l["ema50"]: be += 1
    if l["macd"] > l["macd_signal"]: bu += 1
    elif l["macd"] < l["macd_signal"]: be += 1
    if l["rsi"] > 55: bu += 1
    elif l["rsi"] < 45: be += 1
    if bu > be: return "BULLISH", 55 + 10*bu, {"trend": "USD strength"}
    if be > bu: return "BEARISH", 55 + 10*be, {"trend": "USD weakness"}
    return "NEUTRAL", 50, {"trend": "USD neutral"}




def get_pair_usd_context(pair_name, dxy_bias="NEUTRAL"):
    b, q = parse_pair_currencies(pair_name)
    if not b or not q: return 0.0, "لا تأثير مباشر"
    if "USD" not in (b, q): return 0.0, "تأثير غير مباشر"
    if b == "USD":
        if dxy_bias == "BULLISH": return 1.0, "قوة الدولار تدعم"
        if dxy_bias == "BEARISH": return -1.0, "ضعف الدولار يضغط"
    else:
        if dxy_bias == "BULLISH": return -1.0, "قوة الدولار تضغط"
        if dxy_bias == "BEARISH": return 1.0, "ضعف الدولار يدعم"
    return 0.0, "محايد"




@st.cache_data(ttl=300, show_spinner=False)
def get_gold_dxy_correlation():
    d = get_historical_data("DX-Y.NYB", "3mo", "4h")
    g = get_historical_data("GC=F", "3mo", "4h")
    if d is None or g is None: return None
    a = pd.concat([d["close"].pct_change(), g["close"].pct_change()],
                 axis=1, join="inner").dropna()
    if len(a) < 30: return None
    return float(a.iloc[:,0].rolling(30).corr(a.iloc[:,1]).iloc[-1])




def detect_regime(df):
    l = df.iloc[-1]
    atr = safe_float(l["atr"], np.nan)
    price = safe_float(l["close"], np.nan)
    if not np.isfinite(atr) or atr <= 0 or price <= 0:
        return "UNKNOWN", 50.0
    ema_spread = l["ema20"] - l["ema50"]
    ts = abs(ema_spread) / atr
    if ts >= 0.5:
        return ("TREND_BULLISH" if ema_spread > 0 else "TREND_BEARISH"), 75
    try:
        bw_series = (df["bb_upper"] - df["bb_lower"]) / df["close"]
        bw_mean = bw_series.rolling(100).mean().iloc[-1]
        bw_std = bw_series.rolling(100).std().iloc[-1]
        bw_now = bw_series.iloc[-1]
        if (np.isfinite(bw_std) and bw_std > 0
            and (bw_now - bw_mean) / bw_std < -0.7):
            return "COMPRESSION", 65
    except Exception:
        pass
    return "RANGE", 55








HTF_OPPOSING_LEVEL_BUFFER_ATR = 0.45


@st.cache_data(ttl=180, show_spinner=False)
def htf_zone_filter(symbol, direction, profile_key):
    """H4 context + nearby opposing swing filter. Returns structured location metadata."""
    empty_meta = {"level": None, "distance_atr": None, "buffer_atr": HTF_OPPOSING_LEVEL_BUFFER_ATR,
                  "side": None, "direction": direction}
    try:
        d, source = get_timeframe_data_with_source(symbol, "6mo", "4h")
        if d is None or len(d) < 80:
            return False, f"H4 DATA_UNAVAILABLE ({source}) — لا يمكن اعتماد المنطقة", "UNKNOWN", empty_meta
        x = build_features(d, ASSET_PROFILES[profile_key]); l = x.iloc[-1]
        ip = safe_bool(l.get("in_premium")); id_ = safe_bool(l.get("in_discount"))
        price = safe_float(l.get("close"), np.nan)
        atr = safe_float(l.get("atr"), np.nan)
        if not np.isfinite(price) or not np.isfinite(atr) or atr <= 0:
            return False, "H4 DATA_UNAVAILABLE — السعر/ATR غير صالح", "UNKNOWN", empty_meta
        w = x.tail(80)
        if direction == "BUY":
            highs = w.loc[w.get("swing_high", pd.Series(False, index=w.index)).fillna(False), "high"] if "swing_high" in w else pd.Series(dtype=float)
            above = [safe_float(v, np.nan) for v in highs if safe_float(v, np.nan) > price]
            nearest = min(above) if above else np.nan
            if np.isfinite(nearest) and (nearest-price) <= HTF_OPPOSING_LEVEL_BUFFER_ATR*atr:
                meta = {"level": float(nearest), "distance_atr": float((nearest-price)/atr), "buffer_atr": HTF_OPPOSING_LEVEL_BUFFER_ATR, "side": "RESISTANCE", "direction": direction}
                return False, f"BUY WAIT: مقاومة/سيولة H4 قريبة عند {nearest:.5f} (أقل من {HTF_OPPOSING_LEVEL_BUFFER_ATR:.2f} ATR)", "NEAR_RESISTANCE", meta
            if ip: return False, "BUY مرفوض: H4 Premium", "PREMIUM", empty_meta
            if id_: return True, "BUY في H4 Discount ✓", "DISCOUNT", empty_meta
        elif direction == "SELL":
            lows = w.loc[w.get("swing_low", pd.Series(False, index=w.index)).fillna(False), "low"] if "swing_low" in w else pd.Series(dtype=float)
            below = [safe_float(v, np.nan) for v in lows if safe_float(v, np.nan) < price]
            nearest = max(below) if below else np.nan
            if np.isfinite(nearest) and (price-nearest) <= HTF_OPPOSING_LEVEL_BUFFER_ATR*atr:
                meta = {"level": float(nearest), "distance_atr": float((price-nearest)/atr), "buffer_atr": HTF_OPPOSING_LEVEL_BUFFER_ATR, "side": "SUPPORT", "direction": direction}
                return False, f"SELL WAIT: دعم/سيولة H4 قريبة عند {nearest:.5f} (أقل من {HTF_OPPOSING_LEVEL_BUFFER_ATR:.2f} ATR)", "NEAR_SUPPORT", meta
            if id_: return False, "SELL مرفوض: H4 Discount", "DISCOUNT", empty_meta
            if ip: return True, "SELL في H4 Premium ✓", "PREMIUM", empty_meta
        return True, "H4 منتصف النطاق — السياق محايد", "MID", empty_meta
    except Exception as e:
        return False, f"H4 DATA_UNAVAILABLE: {type(e).__name__}", "UNKNOWN", empty_meta


@st.cache_data(ttl=120, show_spinner=False)
def build_location_execution_plan(symbol, direction, zone, level_meta, profile_key):
    """Keep directional bias separate from execution location; assess break/retest on M5."""
    meta = level_meta or {}
    level = safe_float(meta.get("level"), np.nan)
    side = meta.get("side")
    plan = {"direction": direction, "direction_status": "SUPPORTED_CANDIDATE",
            "entry_status": "BLOCKED_NEAR_OPPOSING_LEVEL", "zone": zone,
            "level": level if np.isfinite(level) else None,
            "distance_atr": meta.get("distance_atr"), "break_confirmed": False,
            "retest_seen": False, "rejection_confirmed": False,
            "setup": "WAIT_FOR_BREAK_AND_RETEST", "invalidation": None,
            "message": "الاتجاه المرشح محفوظ؛ التنفيذ محجوب بسبب قرب مستوى H4 المعاكس."}
    if not np.isfinite(level) or zone not in ("NEAR_SUPPORT", "NEAR_RESISTANCE"):
        plan["entry_status"] = "NO_LOCATION_BLOCK"
        plan["setup"] = "NORMAL_ENTRY_EVALUATION"
        return plan
    try:
        d, source = get_timeframe_data_with_source(symbol, "5d", "5m")
        if d is None or len(d) < 30:
            plan["setup"] = "WAIT_FOR_M5_DATA"
            plan["message"] = "بيانات M5 غير كافية؛ لا يمكن تأكيد كسر أو إعادة اختبار."
            plan["data_source"] = source
            return plan
        x = build_features(d, ASSET_PROFILES[profile_key]).tail(30).copy()
        last = x.iloc[-1]
        atr5 = safe_float(last.get("atr"), np.nan)
        if not np.isfinite(atr5) or atr5 <= 0:
            plan["setup"] = "WAIT_FOR_M5_DATA"
            plan["message"] = "ATR على M5 غير صالح؛ لا يمكن تقييم إعادة الاختبار."
            return plan
        tol = max(0.10 * atr5, 1e-8)
        post_break = None
        closes = x["close"].astype(float).tolist()
        if direction == "SELL" and side == "SUPPORT":
            for i in range(1, len(closes)):
                if closes[i-1] >= level and closes[i] < level:
                    post_break = i
            if post_break is not None:
                plan["break_confirmed"] = True
                later = x.iloc[post_break+1:]
                if len(later):
                    touched = bool((later["high"].astype(float) >= level-tol).any())
                    plan["retest_seen"] = touched
                    plan["rejection_confirmed"] = bool(touched and safe_float(last.get("close"), np.inf) < level and safe_float(last.get("close"), 0) < safe_float(last.get("open"), 0))
            plan["invalidation"] = f"إغلاق M5 مستقر أعلى {level:.5f} بعد إعادة الاختبار"
        elif direction == "BUY" and side == "RESISTANCE":
            for i in range(1, len(closes)):
                if closes[i-1] <= level and closes[i] > level:
                    post_break = i
            if post_break is not None:
                plan["break_confirmed"] = True
                later = x.iloc[post_break+1:]
                if len(later):
                    touched = bool((later["low"].astype(float) <= level+tol).any())
                    plan["retest_seen"] = touched
                    plan["rejection_confirmed"] = bool(touched and safe_float(last.get("close"), -np.inf) > level and safe_float(last.get("close"), 0) > safe_float(last.get("open"), 0))
            plan["invalidation"] = f"إغلاق M5 مستقر أسفل {level:.5f} بعد إعادة الاختبار"
        if plan["rejection_confirmed"]:
            plan["setup"] = "BREAK_RETEST_REJECTION_CONFIRMED_RECHECK_GATES"
            plan["message"] = "تم رصد كسر وإعادة اختبار ورفض سعري على M5؛ أعد تقييم جميع بوابات الدخول، ولا تُفتح الصفقة تلقائيًا."
        elif plan["break_confirmed"] and plan["retest_seen"]:
            plan["setup"] = "WAIT_FOR_RETEST_REJECTION"
            plan["message"] = "الكسر وإعادة الاختبار ظهرا؛ انتظر شمعة رفض وإغلاقًا يؤكد الاتجاه."
        elif plan["break_confirmed"]:
            plan["setup"] = "WAIT_FOR_RETEST"
            plan["message"] = "تم رصد إغلاق M5 بعد المستوى؛ انتظر إعادة الاختبار قبل تقييم الدخول."
        else:
            plan["setup"] = "WAIT_FOR_CONFIRMED_BREAK"
            plan["message"] = "لم يُرصد كسر M5 مؤكد للمستوى؛ لا تطارد السعر قرب الدعم/المقاومة."
        plan["m5_atr"] = float(atr5)
        plan["retest_tolerance"] = float(tol)
        plan["data_source"] = source
    except Exception as e:
        plan["setup"] = "LOCATION_DATA_UNAVAILABLE"
        plan["message"] = f"تعذر تقييم Break & Retest على M5: {type(e).__name__}"
    return plan



def evaluate_htf_discount_exception(direction, htf_pass, htf_msg, htf_zone, smc_setup, entry_checklist, levels, level_valid):
    """Allow a tightly controlled SMC exception to HTF premium/discount context.
    Discount is a context warning, not an automatic block, only for fully
    confirmed same-direction SMC setups with valid risk and >=1.8R TP2.
    """
    result = {"allowed": bool(htf_pass), "exception": False, "status": "PASS" if htf_pass else "BLOCK", "message": htf_msg}
    if htf_pass or not (direction == "SELL" and htf_zone == "DISCOUNT"):
        return result
    smc = smc_setup or {}; checklist = entry_checklist or {}
    same_direction = smc.get("direction") == direction
    fully_confirmed = (smc.get("state") == "ENTRY_CONFIRMED" and
        all(bool(smc.get(k)) for k in ("sweep", "displacement", "fvg", "mitigation", "rejection")))
    checklist_ok = bool(checklist.get("passed", False))
    rr2 = safe_float((levels or {}).get("risk_reward_2"), 0.0)
    risk_ok = bool(level_valid and levels and rr2 >= 1.80)
    if same_direction and fully_confirmed and checklist_ok and risk_ok:
        result.update(allowed=True, exception=True, status="EXCEPTION_PASS",
            message=(f"⚠️ SELL داخل HTF Discount — استثناء مشروط: SMC مكتمل + Checklist PASS + TP2 RR 1:{rr2:.2f}"))
    else:
        missing=[]
        if not same_direction: missing.append("اتجاه SMC غير متوافق")
        if not fully_confirmed: missing.append("نموذج SMC غير مكتمل")
        if not checklist_ok: missing.append("Entry Checklist غير مكتمل")
        if not risk_ok: missing.append("المخاطر غير صالحة أو RR TP2 أقل من 1.80")
        result.update(status="WAIT_EXCEPTION", message="SELL في HTF Discount — WAIT: " + "؛ ".join(missing))
    return result



@st.cache_data(ttl=120, show_spinner=False)
def ltf_entry_trigger(symbol, direction, profile_key):
    """Require a real M15/M5 directional trigger; unavailable data is not a pass."""
    try:
        found = []
        for tf, period, interval in (("M15", "30d", "15m"), ("M5", "5d", "5m")):
            d, source = get_timeframe_data_with_source(symbol, period, interval)
            if d is None or len(d) < 60:
                continue
            x = build_features(d, ASSET_PROFILES[profile_key])
            if len(x) < 3: continue
            l, prev = x.iloc[-1], x.iloc[-2]
            o, c = safe_float(l.get("open"), np.nan), safe_float(l.get("close"), np.nan)
            h, lo = safe_float(l.get("high"), np.nan), safe_float(l.get("low"), np.nan)
            po, pc = safe_float(prev.get("open"), np.nan), safe_float(prev.get("close"), np.nan)
            atr = safe_float(l.get("atr"), np.nan)
            if not all(np.isfinite(v) for v in (o,c,h,lo,po,pc,atr)) or atr <= 0: continue
            if direction == "BUY":
                bos = safe_bool(l.get("bos_bullish")) or safe_bool(l.get("mss_bullish"))
                sweep = safe_bool(l.get("liquidity_sweep_bullish")) and c > o
                engulf = c > o and pc < po and c >= po and o <= pc and safe_bool(l.get("fvg_bullish"))
                impulse = c > o and (c-o) >= 0.35*atr and c > safe_float(prev.get("high"), np.inf)
            else:
                bos = safe_bool(l.get("bos_bearish")) or safe_bool(l.get("mss_bearish"))
                sweep = safe_bool(l.get("liquidity_sweep_bearish")) and c < o
                engulf = c < o and pc > po and c <= po and o >= pc and safe_bool(l.get("fvg_bearish"))
                impulse = c < o and (o-c) >= 0.35*atr and c < safe_float(prev.get("low"), -np.inf)
            if bos or sweep or engulf or impulse:
                reason = "BOS/MSS" if bos else "Sweep + rejection" if sweep else "Engulfing + FVG" if engulf else "Displacement candle"
                found.append(f"{tf}: {reason} ({source})")
        if found:
            return True, "تأكيد دخول قصير المدى: " + " | ".join(found)
        return False, "لا يوجد Trigger مؤكد على M15/M5 — انتظر كسرًا أو Sweep/رفضًا أو Displacement"
    except Exception as e:
        return False, f"LTF DATA_UNAVAILABLE: {type(e).__name__}"



def session_filter(pair_name, strict=True):
    h = datetime.now(timezone.utc).hour
    lo = 7 <= h <= 16; no = 12 <= h <= 21; ov = 12 <= h <= 16; asi = 0 <= h <= 7
    a = asset_type_from_name(pair_name)
    if a == "crypto":
        if ov: return True, "Overlap", "OVERLAP"
        return True, "Crypto 24/7", "CRYPTO"
    if a == "gold":
        if ov: return True, "Overlap مثالي ✅", "OVERLAP"
        if lo or no: return True, "جلسة نشطة ✅", "ACTIVE"
        if strict: return False, "خارج جلسات الذهب", "DEAD"
        return True, "غير مشدّد", "OFF"
    if strict and asi: return False, "آسيوية — سيولة منخفضة", "ASIAN"
    if ov: return True, "Overlap ✅", "OVERLAP"
    if lo or no: return True, "جلسة نشطة ✅", "ACTIVE"
    if strict: return False, "خارج الجلسات", "DEAD"
    return True, "غير مشدّد", "OFF"




def volatility_regime_filter(df):
    a = df["atr"].dropna() if "atr" in df.columns else pd.Series()
    if len(a) < 100: return True, "بيانات قليلة", "NORMAL"
    ca = a.iloc[-1]; am = a.rolling(100).mean().iloc[-1]; ast = a.rolling(100).std().iloc[-1]
    if not np.isfinite(ast) or ast == 0: return True, "ATR ثابت", "NORMAL"
    z = (ca - am) / ast
    if z < -1.0: return False, f"سوق ميت (Z={z:.1f})", "DEAD"
    if z > 2.5: return False, f"تقلب مفرط (Z={z:.1f})", "CHAOS"
    if 1.5 < z <= 2.5: return True, f"تقلب مرتفع", "HIGH"
    if -1.0 <= z < -0.3: return True, f"تقلب منخفض", "LOW"
    return True, f"طبيعي (Z={z:.1f})", "NORMAL"




def weighted_confluence(pillar_data, direction):
    w = {"structure": 30, "trend": 20, "context": 20, "momentum": 15, "volume": 15}
    t = 0.0
    for p, wt in w.items():
        raw = safe_float(pillar_data.get(direction, {}).get(p), 0)
        s = clamp(raw, 0, 100)
        if s >= 70: t += wt
        elif s >= 50: t += wt * 0.5
        elif s < 30: t -= wt * 0.3
    return clamp(t, 0, 100)




def compute_soft_penalty(items, strict=False):
    if not items or not strict: return 0.0, []
    si = sorted([i for i in items if i[1] > 0], key=lambda x: x[1], reverse=True)[:SOFT_PENALTY_TOP_N]
    w = [1.0, 0.5, 0.25]
    tot = sum(p*w for (_,p), w in zip(si, w))
    return min(tot, MAX_SOFT_PENALTY), si




def news_time_block(events, pair_name, window=45):
    if not events: return False, ""
    now = datetime.now(timezone.utc)
    b, q = parse_pair_currencies(pair_name)
    curs = {b, q} if b and q else {"USD"}
    cmap = {"US":"USD","EU":"EUR","GB":"GBP","JP":"JPY","CH":"CHF",
            "AU":"AUD","NZ":"NZD","CA":"CAD"}
    for e in events:
        imp = str(e.get("impact","")).strip().lower()
        if imp not in ("high","3","high impact"): continue
        c = str(e.get("country","")).strip().upper()
        if cmap.get(c, c) not in curs: continue
        try:
            ds = e.get("date","")
            if not ds: continue
            et = pd.to_datetime(ds)
            if et.tzinfo is None: et = et.tz_localize("UTC")
            if abs((et - now).total_seconds())/60 < window:
                return True, f"خبر {e.get('event')} خلال {window}د"
        except Exception: continue
    return False, ""




def displacement_check(df, direction):
    if len(df) < 2: return False, "بيانات قليلة"
    l = df.iloc[-1]; atr = safe_float(l.get("atr"), 0)
    if atr <= 0: return False, "ATR غير صالح"
    b = abs(l["close"] - l["open"])
    if b < 1.5 * atr: return False, f"لا Displacement ({b/atr:.1f}x)"
    if direction == "BUY" and l["close"] < l["open"]: return False, "ضد BUY"
    if direction == "SELL" and l["close"] > l["open"]: return False, "ضد SELL"
    return True, f"Displacement {b/atr:.1f}x ✅"




def in_kill_zone(asset_type):
    h = datetime.now(timezone.utc).hour
    if asset_type == "crypto": return True, "Crypto 24/7"
    for n, (s, e) in KILL_ZONES.items():
        if s <= h < e: return True, f"{n} ✅"
    return False, "خارج Kill Zones"




def ote_filter(df, direction):
    sh = get_last_two_swings(df, "high"); sl = get_last_two_swings(df, "low")
    if not sh or not sl: return True, "OTE غير متاح"
    sh_v = sh[-1][1]; sl_v = sl[-1][1]
    c = df["close"].iloc[-1]; leg = sh_v - sl_v
    if leg <= 0: return True, "موجة غير صالحة"
    if direction == "BUY":
        r = (sh_v - c) / leg
        if 0.55 <= r <= 0.85: return True, f"OTE صاعد {r*100:.0f}% ✅"
        return False, f"خارج OTE ({r*100:.0f}%)"
    else:
        r = (c - sl_v) / leg
        if 0.55 <= r <= 0.85: return True, f"OTE هابط {r*100:.0f}% ✅"
        return False, f"خارج OTE ({r*100:.0f}%)"




@st.cache_data(ttl=600, show_spinner=False)
def weekly_bias(symbol, pair_name):
    d = get_historical_data(symbol, "2y", "1wk")
    if d is None or len(d) < 30: return "NEUTRAL", 0
    try:
        x = build_features(d, profile_for(pair_name))
        if len(x) < 5: return "NEUTRAL", 0
        l = x.iloc[-1]; bu = be = 0
        if l["ema20"] > l["ema50"]: bu += 1
        elif l["ema20"] < l["ema50"]: be += 1
        if l["macd"] > l["macd_signal"]: bu += 1
        elif l["macd"] < l["macd_signal"]: be += 1
        s = structure_state(x)
        if s["bullish"]: bu += 2
        elif s["bearish"]: be += 2
        if bu > be: return "BULLISH", bu
        if be > bu: return "BEARISH", be
        return "NEUTRAL", 0
    except Exception: return "NEUTRAL", 0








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
    atr = safe_float(last.get("atr"), 0.0)
    if not atr or atr <= 0:
        result.update(state="INSUFFICIENT_DATA", label="ATR غير متاح"); return result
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
        row=w.iloc[i]; a=safe_float(row.get("atr"),0)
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



def price_action_engine(df):
    """Independent candle/price-action assessment; current bar only."""
    out = {"buy_score": 0.0, "sell_score": 0.0, "direction": "NEUTRAL",
           "confidence": 0.0, "patterns": [], "evidence": [], "conflicts": [],
           "candle_quality": 0.0, "status": "INSUFFICIENT_DATA"}
    if df is None or len(df) < 3: return out
    x, p = df.iloc[-1], df.iloc[-2]
    vals = [safe_float(x.get(k), np.nan) for k in ("open","high","low","close")]
    pv = [safe_float(p.get(k), np.nan) for k in ("open","high","low","close")]
    if not all(np.isfinite(v) for v in vals+pv): return out
    o,h,l,c = vals; po,ph,pl,pc = pv
    rng=max(h-l,1e-12); body=abs(c-o); uw=h-max(o,c); lw=min(o,c)-l
    br=body/rng; ur=uw/rng; lr=lw/rng; cp=(c-l)/rng
    buy=sell=0.0
    if br>=.70:
        if c>o: buy+=15; out["evidence"].append("جسم صاعد قوي")
        elif c<o: sell+=15; out["evidence"].append("جسم هابط قوي")
    elif br>=.50:
        if c>o: buy+=8
        elif c<o: sell+=8
    if cp>=.80: buy+=12; out["evidence"].append("إغلاق قرب القمة")
    elif cp<=.20: sell+=12; out["evidence"].append("إغلاق قرب القاع")
    if pc<po and c>o and o<=pc and c>=po: buy+=22; out["patterns"].append("BULLISH_ENGULFING")
    if pc>po and c<o and o>=pc and c<=po: sell+=22; out["patterns"].append("BEARISH_ENGULFING")
    if lr>=.55 and br<=.35 and cp>=.60: buy+=18; out["patterns"].append("BULLISH_PIN_BAR")
    if ur>=.55 and br<=.35 and cp<=.40: sell+=18; out["patterns"].append("BEARISH_PIN_BAR")
    if lw>=2*max(body,1e-12) and uw<=body and cp>=.60: buy+=10; out["patterns"].append("HAMMER")
    if uw>=2*max(body,1e-12) and lw<=body and cp<=.40: sell+=10; out["patterns"].append("SHOOTING_STAR")
    if h<ph and l>pl: out["patterns"].append("INSIDE_BAR"); out["evidence"].append("Inside bar — ضغط وانتظار كسر")
    if h>ph and l<pl:
        out["patterns"].append("OUTSIDE_BAR")
        if c>pc: buy+=8
        elif c<pc: sell+=8
    if br<=.10:
        out["patterns"].append("DOJI"); out["conflicts"].append("تردد شمعة")
        buy*=.8; sell*=.8
    atr=safe_float(x.get("atr"),np.nan); body_atr=body/atr if np.isfinite(atr) and atr>0 else 0
    if body_atr>=1:
        if c>o: buy+=10
        elif c<o: sell+=10
    elif body_atr>=.6:
        if c>o: buy+=5
        elif c<o: sell+=5
    out["candle_quality"]=round(min(100,br*50+cp*25+min(body_atr,2)*12.5),2)
    buy=clamp(buy,0,100); sell=clamp(sell,0,100)
    out.update(buy_score=round(buy,2),sell_score=round(sell,2),status="AVAILABLE")
    if buy>=30 and buy>sell*1.25: out.update(direction="BUY",confidence=buy)
    elif sell>=30 and sell>buy*1.25: out.update(direction="SELL",confidence=sell)
    elif buy or sell: out["conflicts"].append("إشارات شموع متعارضة/ضعيفة")
    return out



def entry_checklist_engine(df, direction, pa=None, smc_setup=None, mtf_bias="NEUTRAL", weekly_bias="NEUTRAL"):
    """Strict, explainable entry checklist: trend, momentum, pullback, trigger.
    Returns a diagnostic checklist; callers may use passed status as an execution gate.
    Pullback zones are proxies (EMA/VWAP/FVG/OB), not institutional certainty.
    """
    out={"direction":direction,"checks":{},"passed":False,"pass_count":0,"total":4,
         "status":"INSUFFICIENT_DATA","reasons":[],"pullback_zone":None,"trigger_type":None}
    if df is None or len(df)<5 or direction not in ("BUY","SELL"):
        return out
    x=df.iloc[-1]; prev=df.iloc[-2]; pa=pa or {}; smc_setup=smc_setup or {}
    close=safe_float(x.get("close"),np.nan); atr=safe_float(x.get("atr"),np.nan)
    ema20=safe_float(x.get("ema20"),np.nan); ema50=safe_float(x.get("ema50"),np.nan); ema200=safe_float(x.get("ema200"),np.nan)
    rsi=safe_float(x.get("rsi"),50); macd=safe_float(x.get("macd"),np.nan); macds=safe_float(x.get("macd_signal"),np.nan)
    if not np.isfinite(close) or not np.isfinite(atr) or atr<=0:
        return out
    # 1) Trend: local EMA structure/price plus at least one HTF alignment where available.
    if direction=="BUY":
        local=(np.isfinite(ema20) and np.isfinite(ema50) and ema20>=ema50 and close>=ema50) or (np.isfinite(ema50) and close>ema50 and (mtf_bias=="BULLISH" or weekly_bias=="BULLISH"))
        htf=(mtf_bias in ("BULLISH","NEUTRAL") and weekly_bias in ("BULLISH","NEUTRAL"))
    else:
        local=(np.isfinite(ema20) and np.isfinite(ema50) and ema20<=ema50 and close<=ema50) or (np.isfinite(ema50) and close<ema50 and (mtf_bias=="BEARISH" or weekly_bias=="BEARISH"))
        htf=(mtf_bias in ("BEARISH","NEUTRAL") and weekly_bias in ("BEARISH","NEUTRAL"))
    trend_ok=bool(local and htf)
    out["checks"]["trend"]={"pass":trend_ok,"label":"Trend Alignment","detail":f"EMA alignment / HTF: {'متوافق' if trend_ok else 'غير متوافق'}"}
    # 2) Momentum: RSI directional mid-zone and MACD alignment (when available).
    if direction=="BUY":
        rsi_ok=42<=rsi<=72; macd_ok=(not np.isfinite(macd) or not np.isfinite(macds) or macd>=macds)
    else:
        rsi_ok=28<=rsi<=58; macd_ok=(not np.isfinite(macd) or not np.isfinite(macds) or macd<=macds)
    momentum_ok=bool(rsi_ok and macd_ok)
    out["checks"]["momentum"]={"pass":momentum_ok,"label":"Momentum","detail":f"RSI={rsi:.1f}; MACD {'aligned' if macd_ok else 'against'}"}
    # 3) Pullback: proximity to dynamic/SMC zones within 0.35 ATR.
    candidates=[]
    for name,key in (("EMA20","ema20"),("EMA50","ema50"),("VWAP","vwap")):
        val=safe_float(x.get(key),np.nan)
        if np.isfinite(val): candidates.append((name,val,abs(close-val)/atr))
    # Latest direction-specific FVG and OB zones from recent feature history.
    f_lo,f_hi,f_flag=("fvg_bull_low","fvg_bull_high","fvg_bullish") if direction=="BUY" else ("fvg_bear_low","fvg_bear_high","fvg_bearish")
    if all(k in df.columns for k in (f_lo,f_hi,f_flag)):
        zhist=df.tail(40)
        valid=zhist[zhist[f_flag].fillna(False).astype(bool)]
        if len(valid):
            row=valid.iloc[-1]; lo=safe_float(row.get(f_lo),np.nan); hi=safe_float(row.get(f_hi),np.nan)
            if np.isfinite(lo) and np.isfinite(hi) and hi>lo:
                dist=0.0 if lo<=close<=hi else min(abs(close-lo),abs(close-hi))/atr
                candidates.append(("FVG",(lo+hi)/2,dist))
    ob_flag="order_block_bullish" if direction=="BUY" else "order_block_bearish"
    if all(k in df.columns for k in (ob_flag,"ob_low","ob_high")):
        valid=df.tail(40)[df.tail(40)[ob_flag].fillna(False).astype(bool)]
        if len(valid):
            row=valid.iloc[-1]; lo=safe_float(row.get("ob_low"),np.nan); hi=safe_float(row.get("ob_high"),np.nan)
            if np.isfinite(lo) and np.isfinite(hi) and hi>lo:
                dist=0.0 if lo<=close<=hi else min(abs(close-lo),abs(close-hi))/atr
                candidates.append(("OB",(lo+hi)/2,dist))
    # Also use SMC setup zone midpoint if available.
    zlo=safe_float(smc_setup.get("zone_low"),np.nan); zhi=safe_float(smc_setup.get("zone_high"),np.nan)
    if np.isfinite(zlo) and np.isfinite(zhi) and zhi>=zlo:
        mid=(zlo+zhi)/2; dist=0 if zlo<=close<=zhi else min(abs(close-zlo),abs(close-zhi))/atr
        candidates.append(("SMC_ZONE",mid,dist))
    nearest=min(candidates,key=lambda q:q[2]) if candidates else None
    pullback_ok=bool(nearest and nearest[2]<=0.35)
    out["pullback_zone"]={"name":nearest[0],"price":nearest[1],"distance_atr":round(nearest[2],3)} if nearest else None
    out["checks"]["pullback"]={"pass":pullback_ok,"label":"Pullback to Zone","detail":(f"قريب من {nearest[0]} ({nearest[2]:.2f} ATR)" if nearest else "لا توجد منطقة رجوع معروفة/صالحة")}
    # 4) Trigger: directional PA pattern or close breaks previous candle extreme, with minimum body.
    o=safe_float(x.get("open"),np.nan); ph=safe_float(prev.get("high"),np.nan); pl=safe_float(prev.get("low"),np.nan)
    body=abs(close-o) if np.isfinite(o) else 0
    pa_dir=pa.get("direction","NEUTRAL")
    pats=[str(v).upper() for v in pa.get("patterns",[])]
    if direction=="BUY":
        break_trigger=np.isfinite(ph) and close>ph; pa_trigger=pa_dir=="BUY" or any("BULLISH" in v or v=="HAMMER" for v in pats)
        candle_ok=np.isfinite(o) and close>o and body>=0.25*atr
    else:
        break_trigger=np.isfinite(pl) and close<pl; pa_trigger=pa_dir=="SELL" or any("BEARISH" in v or v=="SHOOTING_STAR" for v in pats)
        candle_ok=np.isfinite(o) and close<o and body>=0.25*atr
    trigger_ok=bool(candle_ok and (break_trigger or pa_trigger))
    trigger_type="Previous-bar break" if break_trigger and candle_ok else ("Price Action confirmation" if pa_trigger and candle_ok else None)
    out["trigger_type"]=trigger_type
    out["checks"]["trigger"]={"pass":trigger_ok,"label":"Entry Trigger","detail":trigger_type or "لا يوجد Trigger اتجاهي مؤكد"}
    passed=[v["pass"] for v in out["checks"].values()]
    out["pass_count"]=sum(passed)
    core_ok=all(bool(out["checks"].get(k,{}).get("pass")) for k in ("trend","momentum","trigger"))
    # Balanced execution: allow a 3/4 setup when ONLY the pullback is missing.
    # This avoids missing strong impulse/reversal entries while preserving core confirmation.
    out["balanced_pullback_exception"]=bool(core_ok and not out["checks"].get("pullback",{}).get("pass"))
    out["passed"]=bool(all(passed) or out["balanced_pullback_exception"])
    out["status"]="CHECKLIST_PASS" if out["passed"] else "WAIT_CHECKLIST"
    out["reasons"]=[v["detail"] for v in out["checks"].values() if not v["pass"]]
    return out

def unified_intelligence_engine(base_buy, base_sell, pa, smc_setup):
    """Blend legacy score with independent PA and sequential SMC evidence."""
    state_weights={"ENTRY_CONFIRMED":100,"WAITING_FOR_CONFIRMATION":72,
      "WAITING_FOR_RETRACEMENT":58,"WAITING_FOR_FVG":48,
      "WAITING_FOR_DISPLACEMENT":38,"WAITING_FOR_SWEEP":28,"NO_SETUP":15}
    state=smc_setup.get("state","NO_SETUP")
    seq=state_weights.get(state,0) if smc_setup.get("state") not in ("INSUFFICIENT_DATA",) else 0
    sd=smc_setup.get("direction","NEUTRAL")
    pb=safe_float(pa.get("buy_score"),0); ps=safe_float(pa.get("sell_score"),0)
    sb=seq if sd=="BUY" else 0; ss=seq if sd=="SELL" else 0
    # Legacy model retains 82%; PA adds 10%, sequential SMC adds 8%.
    buy=clamp(.82*base_buy+.10*pb+.08*sb,0,100)
    sell=clamp(.82*base_sell+.10*ps+.08*ss,0,100)
    direction="BUY" if buy>sell else "SELL" if sell>buy else "WAIT"
    conflicts=[]; hard=False
    if direction=="BUY" and ps>=65 and pb<35: conflicts.append("Price Action قوي ضد BUY"); hard=True
    if direction=="SELL" and pb>=65 and ps<35: conflicts.append("Price Action قوي ضد SELL"); hard=True
    if direction in ("BUY","SELL") and sd in ("BUY","SELL") and sd!=direction:
        conflicts.append(f"SMC {sd} يعارض الاتجاه المرشح {direction}؛ حالة النموذج {state}")
        if seq >= 58:
            hard=True
    return {"buy_score":round(buy,2),"sell_score":round(sell,2),
      "direction":direction,"pa_buy":pb,"pa_sell":ps,"pa_direction":pa.get("direction"),
      "pa_patterns":pa.get("patterns",[]),"pa_evidence":pa.get("evidence",[]),
      "pa_conflicts":pa.get("conflicts",[]),"pa_quality":pa.get("candle_quality",0),
      "smc_sequence_score":seq,"smc_sequence_direction":sd,"smc_sequence_state":state,
      "conflicts":conflicts,"hard_conflict":hard,
      "weights":{"legacy":82,"price_action":10,"smc_sequence":8}}


def directional_score(df, pair_name, symbol, dxy_bias=None, gold_corr=None,
                     ccy_strength=None, rate_diff=0.0, risk=None, bonds=None):
    l = df.iloc[-1]
    sc = {"BUY": {k: 0.0 for k in PILLAR_WEIGHTS},
          "SELL": {k: 0.0 for k in PILLAR_WEIGHTS}}
    rs = []
    s = structure_state(df)
    if s["bullish"]: sc["BUY"]["structure"] += 45; rs.append("هيكل صاعد")
    elif s["bearish"]: sc["SELL"]["structure"] += 45; rs.append("هيكل هابط")
    recent = df.iloc[-5:]
    if recent["bos_bullish"].any(): sc["BUY"]["structure"] += 35; rs.append("BOS صاعد")
    if recent["bos_bearish"].any(): sc["SELL"]["structure"] += 35; rs.append("BOS هابط")
    if recent["mss_bullish"].any(): sc["BUY"]["structure"] += 20; rs.append("MSS صاعد")
    if recent["mss_bearish"].any(): sc["SELL"]["structure"] += 20; rs.append("MSS هابط")
    if recent["liquidity_sweep_bullish"].any(): sc["BUY"]["structure"] += 25
    if recent["liquidity_sweep_bearish"].any(): sc["SELL"]["structure"] += 25
    if recent["order_block_bullish"].any(): sc["BUY"]["structure"] += 15
    if recent["order_block_bearish"].any(): sc["SELL"]["structure"] += 15
    if recent["fvg_bullish"].any(): sc["BUY"]["structure"] += 10
    if recent["fvg_bearish"].any(): sc["SELL"]["structure"] += 10
    if safe_bool(l.get("in_discount")): sc["BUY"]["structure"] += 10
    if safe_bool(l.get("in_premium")): sc["SELL"]["structure"] += 10
    # Trend/momentum are derived from structure and displacement, not lagging RSI/MACD/EMA.
    if s.get("bullish"):
        sc["BUY"]["trend"] += 80
    elif s.get("bearish"):
        sc["SELL"]["trend"] += 80
    if recent.get("displacement_bullish", pd.Series(False, index=recent.index)).fillna(False).any():
        sc["BUY"]["momentum"] += 65; rs.append("Displacement صاعد")
    if recent.get("displacement_bearish", pd.Series(False, index=recent.index)).fillna(False).any():
        sc["SELL"]["momentum"] += 65; rs.append("Displacement هابط")
    if candle_confirmation(df, "BUY"):
        sc["BUY"]["momentum"] += 20
    if candle_confirmation(df, "SELL"):
        sc["SELL"]["momentum"] += 20
    # Raw traded/tick volume and candle direction are supporting context only;
    # the M15 Volume Profile is evaluated independently as POC/VAH/VAL below.
    vol_col = "volume" if "volume" in df.columns else "tick_volume" if "tick_volume" in df.columns else None
    if vol_col:
        va = pd.to_numeric(df[vol_col], errors="coerce").rolling(20).mean().iloc[-1]
        lv = safe_float(l.get(vol_col), 0)
        if np.isfinite(va) and va > 0 and lv > va:
            if l["close"] > l["open"]: sc["BUY"]["volume"] += 65
            elif l["close"] < l["open"]: sc["SELL"]["volume"] += 65
    if dxy_bias is None: dxy_bias, _, _ = get_dxy_context()
    ui, um = get_pair_usd_context(pair_name, dxy_bias=dxy_bias)
    if ui > 0: sc["BUY"]["context"] += 25; rs.append("DXY يدعم")
    elif ui < 0: sc["SELL"]["context"] += 25; rs.append("DXY يدعم")
    if "Gold" in pair_name or "XAU" in pair_name.upper():
        if gold_corr is None: gold_corr = get_gold_dxy_correlation()
        if gold_corr is not None:
            if gold_corr <= -0.50 and dxy_bias == "BEARISH": sc["BUY"]["context"] += 15
            elif gold_corr <= -0.50 and dxy_bias == "BULLISH": sc["SELL"]["context"] += 15
    fb, fs, fd = get_fundamental_score(pair_name, ccy_strength=ccy_strength,
                                       rate_diff=rate_diff, risk=risk, bonds=bonds)
    sc["BUY"]["context"] += fb * 0.6; sc["SELL"]["context"] += fs * 0.6
    if fb > 20: rs.append("أساسي BUY")
    if fs > 20: rs.append("أساسي SELL")
    reg, _ = detect_regime(df)
    if reg == "TREND_BULLISH": sc["BUY"]["context"] += 15
    elif reg == "TREND_BEARISH": sc["SELL"]["context"] += 15
    tb = ts = 0.0
    for p, w in PILLAR_WEIGHTS.items():
        sc["BUY"][p] = clamp(sc["BUY"][p], 0, 100)
        sc["SELL"][p] = clamp(sc["SELL"][p], 0, 100)
        tb += sc["BUY"][p] * w; ts += sc["SELL"][p] * w
    dv = None  # RSI-based divergence is intentionally excluded from signal decisions.
    return {"buy": clamp(tb, 0, 100), "sell": clamp(ts, 0, 100),
            "pillars": sc, "reasons": rs, "dxy_bias": dxy_bias, "usd_msg": um,
            "regime": reg, "divergence": dv, "fund_details": fd,
            "fund_buy": fb, "fund_sell": fs}




def get_fundamental_score(pair_name, ccy_strength=None, rate_diff=0.0,
                          risk=None, bonds=None, sentiment=None):
    if ccy_strength is None: ccy_strength = get_currency_strength_matrix()
    if risk is None: risk = get_risk_sentiment()
    if bonds is None: bonds = get_bond_yields()
    b, q = parse_pair_currencies(pair_name)
    bb = 0.0; sb = 0.0; det = []
    if ccy_strength and b in ccy_strength and q in ccy_strength:
        bstr = ccy_strength[b]; qstr = ccy_strength[q]; cd = bstr - qstr
        det.append({"factor": "Currency Strength", "base_val": bstr,
                    "quote_val": qstr, "diff": cd})
        if cd > 20: bb += 35
        elif cd > 10: bb += 20
        elif cd < -20: sb += 35
        elif cd < -10: sb += 20
    if abs(rate_diff) >= 0.5:
        det.append({"factor": "Rate Differential", "diff": rate_diff})
        if rate_diff > 2.0: bb += 18
        elif rate_diff > 1.0: bb += 10
        elif rate_diff < -2.0: sb += 18
        elif rate_diff < -1.0: sb += 10
    if risk and risk.get("bias_impact", 0) != 0:
        det.append({"factor": "Risk Sentiment", "mode": risk["risk_mode"]})
        if risk["risk_mode"] == "RISK-OFF":
            if b in RISK_OFF_CURRENCIES and q not in RISK_OFF_CURRENCIES: bb += 12
            elif q in RISK_OFF_CURRENCIES and b not in RISK_OFF_CURRENCIES: sb += 12
        elif risk["risk_mode"] == "RISK-ON":
            if b in RISK_ON_CURRENCIES and q not in RISK_ON_CURRENCIES: bb += 12
            elif q in RISK_ON_CURRENCIES and b not in RISK_ON_CURRENCIES: sb += 12
    if bonds:
        bbb, bsb, bmsg = get_bond_bias_for_pair(pair_name, bonds)
        if bbb > 0 or bsb > 0:
            det.append({"factor": "Bond Yields", "buy": bbb, "sell": bsb, "msg": bmsg})
            bb += bbb; sb += bsb
    return clamp(bb, 0, 100), clamp(sb, 0, 100), det




def confirmation_gate(df, direction, pillar_scores, regime, mtf_bias="NEUTRAL",
                      mtf_conf=50.0, profile=None, weekly_bias_val="NEUTRAL"):
    if df is None or len(df) < 30: return False, 0.0, ["بيانات قليلة"], ["DATA"]
    profile = profile or ASSET_PROFILES["forex"]
    l = df.iloc[-1]; sc = 0.0; rs = []; bl = []
    if (direction == "BUY" and regime == "TREND_BULLISH") or \
       (direction == "SELL" and regime == "TREND_BEARISH"):
        sc += 20; rs.append("Regime متوافق")
    elif regime == "RANGE": sc += 15; rs.append("Range")
    elif regime == "COMPRESSION": sc += 12; rs.append("Compression")
    else: bl.append("Regime غير متوافق")
    if (direction == "BUY" and mtf_bias == "BULLISH") or \
       (direction == "SELL" and mtf_bias == "BEARISH"):
        sc += 25 * min(mtf_conf/95, 1); rs.append("MTF متوافق")
    elif mtf_bias != "NEUTRAL": bl.append("MTF ضد الاتجاه")
    if (direction == "BUY" and weekly_bias_val == "BULLISH") or \
       (direction == "SELL" and weekly_bias_val == "BEARISH"):
        sc += 15; rs.append("Weekly متوافق")
    elif weekly_bias_val != "NEUTRAL": bl.append("Weekly ضد الاتجاه")
    stx = structure_state(df)
    structure_ok = bool(stx.get("bullish")) if direction == "BUY" else bool(stx.get("bearish"))
    if structure_ok: sc += 20; rs.append("SMC structure aligned")
    else: bl.append("SMC structure not aligned")
    if candle_confirmation(df, direction): sc += 10; rs.append("Price Action candle confirmed")
    else: bl.append("Price Action candle not confirmed")
    smc_s, smc_r = smc_quality(df)
    if smc_s >= 40: sc += 15; rs.extend(smc_r[:3])
    elif smc_s < 20: bl.append("SMC ضعيف")
    own = sum(float(v) for v in pillar_scores.get(direction, {}).values())
    opp = sum(float(v) for v in pillar_scores.get(
        "SELL" if direction == "BUY" else "BUY", {}).values())
    if own < 180: bl.append("أدلة ضعيفة")
    if opp > own * 0.85: bl.append("تعارض قوي")
    else: sc += 5
    hard = any(x in bl for x in ("MTF ضد الاتجاه","Regime غير متوافق","Weekly ضد الاتجاه"))
    th = max(55, MIN_EMIT_CONFIDENCE - 10)
    ok = sc >= th and not hard and len(bl) <= 3
    return ok, clamp(sc, 0, 100), rs, bl








def latest_structure_levels(df):
    lo = df.index[df["swing_low"]].tolist()
    hi = df.index[df["swing_high"]].tolist()
    sl = np.nan; sh = np.nan
    if lo:
        pc = "swing_low_price" if "swing_low_price" in df.columns else "low"
        sl = safe_float(df.loc[lo[-1], pc], safe_float(df.loc[lo[-1], "low"]))
    if hi:
        pc = "swing_high_price" if "swing_high_price" in df.columns else "high"
        sh = safe_float(df.loc[hi[-1], pc], safe_float(df.loc[hi[-1], "high"]))
    return sl, sh








def calc_pivot_points(df):
    if len(df) < 2: return None
    l = df.iloc[-1]; h = float(l["high"]); lo = float(l["low"]); c = float(l["close"])
    p = (h + lo + c)/3; rng = h - lo
    if rng <= 0: return None
    return {"pivot": p, "range": rng,
            "r1": 2*p-lo, "r2": p+rng, "r3": h+2*(p-lo),
            "s1": 2*p-h, "s2": p-rng, "s3": lo-2*(h-p),
            "fib_r1": p+0.382*rng, "fib_r2": p+0.618*rng, "fib_r3": p+1.000*rng,
            "fib_s1": p-0.382*rng, "fib_s2": p-0.618*rng, "fib_s3": p-1.000*rng,
            "high": h, "low": lo, "close": c}




def find_impulse_leg(df, direction, lookback=120):
    w = df.iloc[-lookback:].copy() if len(df) > lookback else df.copy()
    if len(w) < 20: return None
    if direction == "BUY":
        pos = int(w["low"].values.argmin())
        if pos >= len(w) - 5:
            sub = w.iloc[:len(w)-5]
            if len(sub) < 10: return None
            w = sub; pos = int(w["low"].values.argmin())
        st = float(w["low"].iloc[pos]); after = w.iloc[pos:]
        if len(after) < 3: return None
        e = float(after["high"].iloc[int(after["high"].values.argmax())])
        if e <= st: return None
        return {"start": st, "end": e, "leg": e-st, "direction": "BUY"}
    else:
        pos = int(w["high"].values.argmax())
        if pos >= len(w) - 5:
            sub = w.iloc[:len(w)-5]
            if len(sub) < 10: return None
            w = sub; pos = int(w["high"].values.argmax())
        st = float(w["high"].iloc[pos]); after = w.iloc[pos:]
        if len(after) < 3: return None
        e = float(after["low"].iloc[int(after["low"].values.argmin())])
        if e >= st: return None
        return {"start": st, "end": e, "leg": st-e, "direction": "SELL"}




def fib_levels_from_impulse(impulse):
    if not impulse: return None
    s, e, lg = impulse["start"], impulse["end"], impulse["leg"]
    d = impulse["direction"]
    def r(p): return e - p*lg if d == "BUY" else e + p*lg
    def x(m): return s + m*lg if d == "BUY" else s - m*lg
    return {"retracement": {"0.382": r(0.382), "0.500": r(0.500),
                            "0.618": r(0.618), "0.786": r(0.786)},
            "extension": {"1.000": e, "1.272": x(1.272), "1.618": x(1.618),
                          "2.000": x(2.000), "2.618": x(2.618)}}








def collect_sr_levels(df, lookback=200):
    lv = []
    w = df.iloc[-lookback:] if len(df) > lookback else df
    if "swing_high" in w.columns:
        pc = "swing_high_price" if "swing_high_price" in w.columns else "high"
        for i in w.index[w["swing_high"]][-5:]:
            v = safe_float(w.loc[i, pc], safe_float(w.loc[i, "high"]))
            if np.isfinite(v): lv.append(v)
    if "swing_low" in w.columns:
        pc = "swing_low_price" if "swing_low_price" in w.columns else "low"
        for i in w.index[w["swing_low"]][-5:]:
            v = safe_float(w.loc[i, pc], safe_float(w.loc[i, "low"]))
            if np.isfinite(v): lv.append(v)
    if len(w) >= 20:
        lv.append(float(w["high"].iloc[-20:].max()))
        lv.append(float(w["low"].iloc[-20:].min()))
    return sorted({l for l in lv if np.isfinite(l) and l > 0})








def detect_inducement(df, direction, lookback=50):
    if len(df) < 20: return None
    work = df.iloc[-lookback:]
    if direction == "BUY":
        swings_l = work.index[work["swing_low"]].tolist()
        swings_h = work.index[work["swing_high"]].tolist()
        if not swings_l or not swings_h: return None
        last_high = swings_h[-1]
        prior = [s for s in swings_l if s < last_high]
        if not prior: return None
        pc = "swing_low_price" if "swing_low_price" in work.columns else "low"
        return safe_float(work.loc[prior[-1], pc],
                          safe_float(work.loc[prior[-1], "low"]))
    else:
        swings_l = work.index[work["swing_low"]].tolist()
        swings_h = work.index[work["swing_high"]].tolist()
        if not swings_l or not swings_h: return None
        last_low = swings_l[-1]
        prior = [s for s in swings_h if s < last_low]
        if not prior: return None
        pc = "swing_high_price" if "swing_high_price" in work.columns else "high"
        return safe_float(work.loc[prior[-1], pc],
                          safe_float(work.loc[prior[-1], "high"]))








def find_nearest_liquidity(df, current_price, direction, lookback=100):
    if len(df) < 10: return []
    work = df.iloc[-lookback:] if len(df) > lookback else df
    levels = []
    if direction == "BUY":
        pc = "swing_high_price" if "swing_high_price" in work.columns else "high"
        for idx in work.index[work["swing_high"]][-5:]:
            lvl = safe_float(work.loc[idx, pc],
                              safe_float(work.loc[idx, "high"]))
            if np.isfinite(lvl) and lvl > current_price:
                levels.append({"name": "BSL", "level": lvl})
        if len(work) >= 20:
            rh = work["high"].iloc[-20:].values
            for i in range(len(rh) - 1):
                for j in range(i + 1, len(rh)):
                    if rh[i] > 0 and abs(rh[i] - rh[j]) / rh[i] < 0.0015:
                        lvl = max(rh[i], rh[j])
                        if lvl > current_price:
                            levels.append({"name": "Equal Highs", "level": lvl})
                        break
    else:
        pc = "swing_low_price" if "swing_low_price" in work.columns else "low"
        for idx in work.index[work["swing_low"]][-5:]:
            lvl = safe_float(work.loc[idx, pc],
                              safe_float(work.loc[idx, "low"]))
            if np.isfinite(lvl) and lvl < current_price:
                levels.append({"name": "SSL", "level": lvl})
        if len(work) >= 20:
            rl = work["low"].iloc[-20:].values
            for i in range(len(rl) - 1):
                for j in range(i + 1, len(rl)):
                    if rl[i] > 0 and abs(rl[i] - rl[j]) / rl[i] < 0.0015:
                        lvl = min(rl[i], rl[j])
                        if lvl < current_price:
                            levels.append({"name": "Equal Lows", "level": lvl})
                        break
    levels.sort(key=lambda x: x["level"], reverse=(direction == "SELL"))
    seen = set(); out = []
    for lv in levels:
        key = round(lv["level"], 5)
        if key not in seen:
            seen.add(key); out.append(lv)
    return out[:5]








def find_nearest_fvg(df, current_price, direction, lookback=100):
    work = df.iloc[-lookback:] if len(df) > lookback else df
    fvgs = []
    if direction == "BUY":
        for idx in work.index[work["fvg_bearish"]]:
            lo = safe_float(work.loc[idx, "fvg_bear_low"], np.nan)
            hi = safe_float(work.loc[idx, "fvg_bear_high"], np.nan)
            if np.isfinite(lo) and np.isfinite(hi) and lo > current_price:
                fvgs.append({"name": "Bear FVG", "low": lo, "high": hi, "mid": (lo+hi)/2})
    else:
        for idx in work.index[work["fvg_bullish"]]:
            lo = safe_float(work.loc[idx, "fvg_bull_low"], np.nan)
            hi = safe_float(work.loc[idx, "fvg_bull_high"], np.nan)
            if np.isfinite(lo) and np.isfinite(hi) and hi < current_price:
                fvgs.append({"name": "Bull FVG", "low": lo, "high": hi, "mid": (lo+hi)/2})
    fvgs.sort(key=lambda x: x["mid"], reverse=(direction == "SELL"))
    return fvgs[:3]








def find_order_block_levels(df, current_price, direction, lookback=100):
    work = df.iloc[-lookback:] if len(df) > lookback else df
    obs = []
    if direction == "BUY":
        for idx in work.index[work["order_block_bullish"]][-5:]:
            lo = safe_float(work.loc[idx, "ob_low"], np.nan)
            hi = safe_float(work.loc[idx, "ob_high"], np.nan)
            if np.isfinite(lo) and np.isfinite(hi) and hi < current_price:
                obs.append({"name": "Bull OB", "low": lo, "high": hi, "mid": (lo+hi)/2})
    else:
        for idx in work.index[work["order_block_bearish"]][-5:]:
            lo = safe_float(work.loc[idx, "ob_low"], np.nan)
            hi = safe_float(work.loc[idx, "ob_high"], np.nan)
            if np.isfinite(lo) and np.isfinite(hi) and lo > current_price:
                obs.append({"name": "Bear OB", "low": lo, "high": hi, "mid": (lo+hi)/2})
    obs.sort(key=lambda x: x["mid"], reverse=(direction == "SELL"))
    return obs[:3]








def calculate_ict_sl_tp(df, direction, current_price, profile):
    atr = safe_float(df["atr"].iloc[-1], np.nan)
    if not np.isfinite(atr) or atr <= 0: return None
    all_levels = []
    idm = detect_inducement(df, direction)
    if idm is not None and np.isfinite(idm):
        all_levels.append((idm, "IDM (ICT)", "ict"))
    obs = find_order_block_levels(df, current_price, direction)
    for ob in obs:
        if direction == "BUY":
            all_levels.append((ob["low"], f"{ob['name']} Low", "ob"))
        else:
            all_levels.append((ob["high"], f"{ob['name']} High", "ob"))
    fvgs = find_nearest_fvg(df, current_price, direction)
    for fv in fvgs:
        if direction == "BUY":
            all_levels.append((fv["low"], f"{fv['name']} Bottom", "fvg"))
        else:
            all_levels.append((fv["high"], f"{fv['name']} Top", "fvg"))
    liq = find_nearest_liquidity(df, current_price, direction)
    for lq in liq:
        all_levels.append((lq["level"], lq["name"], "liq"))
    swing_low, swing_high = latest_structure_levels(df)
    if np.isfinite(swing_low): all_levels.append((swing_low, "Swing Low", "swing"))
    if np.isfinite(swing_high): all_levels.append((swing_high, "Swing High", "swing"))
    ssl = safe_float(df["ssl"].iloc[-1], np.nan)
    bsl = safe_float(df["bsl"].iloc[-1], np.nan)
    if np.isfinite(ssl): all_levels.append((ssl, "SSL", "liquidity"))
    if np.isfinite(bsl): all_levels.append((bsl, "BSL", "liquidity"))
    pv = calc_pivot_points(df)
    if pv:
        for k, nm in (("s1","Pivot S1"),("s2","Pivot S2"),("s3","Pivot S3"),
                      ("r1","Pivot R1"),("r2","Pivot R2"),("r3","Pivot R3"),
                      ("fib_s1","FibPivot S1"),("fib_s2","FibPivot S2"),
                      ("fib_r1","FibPivot R1"),("fib_r2","FibPivot R2")):
            lvl = pv.get(k)
            if lvl and np.isfinite(lvl):
                all_levels.append((lvl, nm, "pivot"))
    imp = find_impulse_leg(df, direction)
    fibs = fib_levels_from_impulse(imp)
    if fibs:
        for k, v in fibs["retracement"].items():
            if np.isfinite(v): all_levels.append((v, f"Fib {k}", "fib"))
        for k, v in fibs["extension"].items():
            if np.isfinite(v): all_levels.append((v, f"Fib ext {k}", "fib"))
    recent_low = float(df["low"].iloc[-10:].min())
    recent_high = float(df["high"].iloc[-10:].max())
    all_levels.append((recent_low, "10-bar Low", "recent"))
    all_levels.append((recent_high, "10-bar High", "recent"))
    for lvl in collect_sr_levels(df, 200):
        if np.isfinite(lvl): all_levels.append((lvl, "S/R", "sr"))




    buffer_price = 0.15 * atr
    if direction == "BUY":
        candidates = [(lvl, nm, src) for lvl, nm, src in all_levels
                      if lvl < current_price - buffer_price]
        candidates.sort(key=lambda x: x[0], reverse=True)
    else:
        candidates = [(lvl, nm, src) for lvl, nm, src in all_levels
                      if lvl > current_price + buffer_price]
        candidates.sort(key=lambda x: x[0])




    min_dist = SL_MIN_DIST_ATR * atr
    max_dist = SL_MAX_DIST_ATR * atr
    chosen_level = None; chosen_name = "ATR Fallback"




    for lvl, nm, src in candidates:
        dist = abs(current_price - lvl)
        if min_dist <= dist <= max_dist:
            chosen_level = lvl; chosen_name = nm; break
    if chosen_level is None and candidates:
        for lvl, nm, src in candidates:
            dist = abs(current_price - lvl)
            if dist >= min_dist:
                chosen_level = lvl; chosen_name = nm; break
        if chosen_level is None:
            chosen_level = candidates[0][0]; chosen_name = candidates[0][1]
    if chosen_level is None:
        if direction == "BUY": chosen_level = current_price - 1.0 * atr
        else: chosen_level = current_price + 1.0 * atr
        chosen_name = "ATR (No levels)"




    if direction == "BUY":
        sl = chosen_level - SL_BUFFER_ATR * atr
    else:
        sl = chosen_level + SL_BUFFER_ATR * atr
    if direction == "BUY":
        if (current_price - sl) < min_dist: sl = current_price - min_dist
    else:
        if (sl - current_price) < min_dist: sl = current_price + min_dist




    risk = abs(current_price - sl)
    if risk <= 0: return None




    liq_tp = find_nearest_liquidity(df, current_price, direction)
    fvgs_tp = find_nearest_fvg(df, current_price, direction)
    tp_cands = []
    if direction == "BUY":
        for lq in liq_tp:
            if lq["level"] > current_price + 0.3 * atr:
                tp_cands.append((lq["level"], lq["name"]))
        for fv in fvgs_tp:
            if fv["mid"] > current_price + 0.3 * atr:
                tp_cands.append((fv["mid"], fv["name"]))
        if pv:
            for k, nm in (("r1","Pivot R1"),("r2","Pivot R2"),("r3","Pivot R3"),
                          ("fib_r1","FibPivot R1"),("fib_r2","FibPivot R2"),
                          ("fib_r3","FibPivot R3")):
                lvl = pv.get(k)
                if lvl and lvl > current_price + 0.3 * atr:
                    tp_cands.append((lvl, nm))
        if fibs:
            for k, v in fibs["extension"].items():
                if v > current_price + 0.3 * atr:
                    tp_cands.append((v, f"Fib ext {k}"))
        if np.isfinite(swing_high) and swing_high > current_price + 0.3 * atr:
            tp_cands.append((swing_high, "Swing High"))
        if np.isfinite(bsl) and bsl > current_price + 0.3 * atr:
            tp_cands.append((bsl, "BSL"))
        for lvl in collect_sr_levels(df, 200):
            if lvl > current_price + 0.5 * atr: tp_cands.append((lvl, "S/R"))
    else:
        for lq in liq_tp:
            if lq["level"] < current_price - 0.3 * atr:
                tp_cands.append((lq["level"], lq["name"]))
        for fv in fvgs_tp:
            if fv["mid"] < current_price - 0.3 * atr:
                tp_cands.append((fv["mid"], fv["name"]))
        if pv:
            for k, nm in (("s1","Pivot S1"),("s2","Pivot S2"),("s3","Pivot S3"),
                          ("fib_s1","FibPivot S1"),("fib_s2","FibPivot S2"),
                          ("fib_s3","FibPivot S3")):
                lvl = pv.get(k)
                if lvl and lvl < current_price - 0.3 * atr:
                    tp_cands.append((lvl, nm))
        if fibs:
            for k, v in fibs["extension"].items():
                if v < current_price - 0.3 * atr:
                    tp_cands.append((v, f"Fib ext {k}"))
        if np.isfinite(swing_low) and swing_low < current_price - 0.3 * atr:
            tp_cands.append((swing_low, "Swing Low"))
        if np.isfinite(ssl) and ssl < current_price - 0.3 * atr:
            tp_cands.append((ssl, "SSL"))
        for lvl in collect_sr_levels(df, 200):
            if lvl < current_price - 0.5 * atr: tp_cands.append((lvl, "S/R"))
    tp_cands.sort(key=lambda x: x[0], reverse=(direction == "SELL"))




    RR1, RR2, RR3 = MIN_RR_TP1, MIN_RR_TP2, MIN_RR_TP3
    min_t1 = current_price + risk * RR1 if direction == "BUY" else current_price - risk * RR1
    min_t2 = current_price + risk * RR2 if direction == "BUY" else current_price - risk * RR2
    min_t3 = current_price + risk * RR3 if direction == "BUY" else current_price - risk * RR3
    valid_t1 = [c for c in tp_cands
                if (direction == "BUY" and c[0] >= min_t1) or
                   (direction == "SELL" and c[0] <= min_t1)]
    if valid_t1: t1, t1n = valid_t1[0]
    else: t1 = min_t1; t1n = f"{RR1}R"
    thr2 = max(min_t2, t1 + 0.3*atr) if direction == "BUY" else min(min_t2, t1 - 0.3*atr)
    valid_t2 = [c for c in tp_cands
                if (direction == "BUY" and c[0] >= thr2) or
                   (direction == "SELL" and c[0] <= thr2)]
    if valid_t2: t2, t2n = valid_t2[0]
    else: t2 = min_t2; t2n = f"{RR2}R"
    thr3 = max(min_t3, t2 + 0.3*atr) if direction == "BUY" else min(min_t3, t2 - 0.3*atr)
    valid_t3 = [c for c in tp_cands
                if (direction == "BUY" and c[0] >= thr3) or
                   (direction == "SELL" and c[0] <= thr3)]
    if valid_t3: t3, t3n = valid_t3[0]
    else: t3 = min_t3; t3n = f"{RR3}R"
    rr1 = abs(t1 - current_price) / risk
    rr2 = abs(t2 - current_price) / risk
    rr3 = abs(t3 - current_price) / risk
    return {"entry": current_price, "stop_loss": sl,
            "target1": t1, "target2": t2, "target3": t3, "risk": risk,
            "risk_reward_1": rr1, "risk_reward_2": rr2, "risk_reward_3": rr3,
            "sources": {"sl": chosen_name, "tp1": t1n, "tp2": t2n, "tp3": t3n},
            "idm": idm, "obs": obs, "fvgs": fvgs, "liq": liq,
            "fibs": fibs, "pivots": pv, "impulse": imp,
            "sl_level_price": chosen_level}








def validate_levels(signal, levels, profile):
    if not levels: return False, "لا مستويات"
    if signal == "BUY":
        if not levels["stop_loss"] < levels["entry"] < levels["target1"]:
            return False, "ترتيب BUY غير صالح"
    else:
        if not levels["target1"] < levels["entry"] < levels["stop_loss"]:
            return False, "ترتيب SELL غير صالح"
    if levels["risk_reward_1"] < 0.70: return False, "TP1 RR منخفض"
    if levels["risk_reward_2"] < 1.10: return False, "TP2 RR منخفض"
    if levels["risk_reward_3"] < 1.60: return False, "TP3 RR منخفض"
    return True, ""








# ============================================================
# FLIP DETECTION
# ============================================================




def detect_reversal_candle(df):
    if len(df) < 3: return []
    last = df.iloc[-1]; prev = df.iloc[-2]
    body = abs(last["close"] - last["open"])
    rng = max(last["high"] - last["low"], 1e-12)
    upper_wick = last["high"] - max(last["close"], last["open"])
    lower_wick = min(last["close"], last["open"]) - last["low"]
    patterns = []
    if lower_wick > 2 * body and upper_wick < body * 0.5:
        patterns.append(("Hammer", "BULLISH", 75))
    if upper_wick > 2 * body and lower_wick < body * 0.5:
        patterns.append(("Shooting Star", "BEARISH", 75))
    if (prev["close"] < prev["open"] and last["close"] > last["open"]
        and last["close"] > prev["open"] and last["open"] < prev["close"]):
        patterns.append(("Bullish Engulfing", "BULLISH", 80))
    if (prev["close"] > prev["open"] and last["close"] < last["open"]
        and last["close"] < prev["open"] and last["open"] > prev["close"]):
        patterns.append(("Bearish Engulfing", "BEARISH", 80))
    if rng > 0 and body / rng < 0.15:
        patterns.append(("Doji", "NEUTRAL", 50))
    if lower_wick > 3 * body and last["close"] > last["open"]:
        patterns.append(("Bullish Pin Bar", "BULLISH", 70))
    if upper_wick > 3 * body and last["close"] < last["open"]:
        patterns.append(("Bearish Pin Bar", "BEARISH", 70))
    return patterns








def check_level_proximity(df, current_price, direction_of_flip, atr):
    levels = []
    tolerance = 0.5 * atr
    if direction_of_flip == "BUY":
        sw_l = get_last_two_swings(df, "low")
        if sw_l:
            for _, lvl in sw_l:
                if abs(current_price - lvl) < tolerance:
                    levels.append((lvl, "Swing Low"))
        pv = calc_pivot_points(df)
        if pv:
            for k, nm in (("s1","Pivot S1"), ("s2","Pivot S2"), ("fib_s1","FibPivot S1")):
                lvl = pv.get(k)
                if lvl and abs(current_price - lvl) < tolerance:
                    levels.append((lvl, nm))
        ssl = safe_float(df["ssl"].iloc[-1], np.nan)
        if np.isfinite(ssl) and abs(current_price - ssl) < tolerance:
            levels.append((ssl, "SSL"))
        obs = find_order_block_levels(df, current_price, "BUY")
        for ob in obs:
            if abs(current_price - ob["mid"]) < tolerance:
                levels.append((ob["mid"], "Bull OB"))
        imp = find_impulse_leg(df, "BUY")
        fibs = fib_levels_from_impulse(imp)
        if fibs:
            for k in ("0.618", "0.786"):
                lvl = fibs["retracement"].get(k)
                if lvl and abs(current_price - lvl) < tolerance:
                    levels.append((lvl, f"Fib {k}"))
    else:
        sw_h = get_last_two_swings(df, "high")
        if sw_h:
            for _, lvl in sw_h:
                if abs(current_price - lvl) < tolerance:
                    levels.append((lvl, "Swing High"))
        pv = calc_pivot_points(df)
        if pv:
            for k, nm in (("r1","Pivot R1"), ("r2","Pivot R2"), ("fib_r1","FibPivot R1")):
                lvl = pv.get(k)
                if lvl and abs(current_price - lvl) < tolerance:
                    levels.append((lvl, nm))
        bsl = safe_float(df["bsl"].iloc[-1], np.nan)
        if np.isfinite(bsl) and abs(current_price - bsl) < tolerance:
            levels.append((bsl, "BSL"))
        obs = find_order_block_levels(df, current_price, "SELL")
        for ob in obs:
            if abs(current_price - ob["mid"]) < tolerance:
                levels.append((ob["mid"], "Bear OB"))
        imp = find_impulse_leg(df, "SELL")
        fibs = fib_levels_from_impulse(imp)
        if fibs:
            for k in ("0.618", "0.786"):
                lvl = fibs["retracement"].get(k)
                if lvl and abs(current_price - lvl) < tolerance:
                    levels.append((lvl, f"Fib {k}"))
    return levels








def detect_signal_flip(df, current_price, original_signal, profile):
    if original_signal not in ("BUY", "SELL"): return None
    atr = safe_float(df["atr"].iloc[-1], np.nan)
    if not np.isfinite(atr) or atr <= 0: return None
    last = df.iloc[-1]
    flip_signal = "SELL" if original_signal == "BUY" else "BUY"
    triggers = []
    total_score = 0.0




    candles = detect_reversal_candle(df) or []
    for pat_name, pat_dir, pat_score in candles:
        if pat_dir == flip_signal:
            triggers.append({"name": f"شمعة {pat_name}", "score": pat_score, "icon": "🕯️"})
            total_score += pat_score * 0.3




    level_hits = check_level_proximity(df, current_price, flip_signal, atr)
    for lvl, lvl_name in level_hits[:2]:
        triggers.append({"name": f"سعر عند {lvl_name}", "score": 70, "icon": "📍"})
        total_score += 25




    if flip_signal == "BUY" and safe_bool(last.get("mss_bullish")):
        triggers.append({"name": "MSS صاعد", "score": 80, "icon": "🔄"}); total_score += 30
    if flip_signal == "SELL" and safe_bool(last.get("mss_bearish")):
        triggers.append({"name": "MSS هابط", "score": 80, "icon": "🔄"}); total_score += 30




    if flip_signal == "BUY" and safe_bool(last.get("liquidity_sweep_bullish")):
        triggers.append({"name": "Liquidity Sweep صاعد", "score": 75, "icon": "💧"}); total_score += 25
    if flip_signal == "SELL" and safe_bool(last.get("liquidity_sweep_bearish")):
        triggers.append({"name": "Liquidity Sweep هابط", "score": 75, "icon": "💧"}); total_score += 25




    dv = detect_divergence(df)
    if flip_signal == "BUY" and dv == "BULLISH":
        triggers.append({"name": "RSI Divergence صاعد", "score": 70, "icon": "📈"}); total_score += 20
    if flip_signal == "SELL" and dv == "BEARISH":
        triggers.append({"name": "RSI Divergence هابط", "score": 70, "icon": "📉"}); total_score += 20




    s_ = structure_state(df)
    if flip_signal == "BUY" and s_["bullish"] and original_signal == "SELL":
        triggers.append({"name": "الهيكل انقلب صاعداً", "score": 85, "icon": "🏗️"}); total_score += 35
    if flip_signal == "SELL" and s_["bearish"] and original_signal == "BUY":
        triggers.append({"name": "الهيكل انقلب هابطاً", "score": 85, "icon": "🏗️"}); total_score += 35




    rsi = safe_float(last.get("rsi"), 50)
    if flip_signal == "BUY" and rsi <= 30:
        triggers.append({"name": f"RSI Oversold ({rsi:.0f})", "score": 65, "icon": "⚡"}); total_score += 15
    if flip_signal == "SELL" and rsi >= 70:
        triggers.append({"name": f"RSI Overbought ({rsi:.0f})", "score": 65, "icon": "⚡"}); total_score += 15




    vwap = safe_float(last.get("vwap"), current_price)
    if flip_signal == "BUY" and current_price > vwap * 1.002:
        triggers.append({"name": "فوق VWAP", "score": 55, "icon": "📊"}); total_score += 10
    if flip_signal == "SELL" and current_price < vwap * 0.998:
        triggers.append({"name": "تحت VWAP", "score": 55, "icon": "📊"}); total_score += 10




    if flip_signal == "BUY" and last["macd"] > last["macd_signal"] and last["macd_histogram"] > 0:
        triggers.append({"name": "MACD انقلب صاعداً", "score": 60, "icon": "📈"}); total_score += 15
    if flip_signal == "SELL" and last["macd"] < last["macd_signal"] and last["macd_histogram"] < 0:
        triggers.append({"name": "MACD انقلب هابطاً", "score": 60, "icon": "📉"}); total_score += 15




    if flip_signal == "BUY" and last["ema20"] > last["ema50"] and original_signal == "SELL":
        triggers.append({"name": "EMA20 > EMA50", "score": 60, "icon": "📈"}); total_score += 12
    if flip_signal == "SELL" and last["ema20"] < last["ema50"] and original_signal == "BUY":
        triggers.append({"name": "EMA20 < EMA50", "score": 60, "icon": "📉"}); total_score += 12




    total_score = clamp(total_score, 0, 100)
    if total_score < 22 or len(triggers) == 0:
        return {"flip_signal": None, "confidence": total_score,
                "triggers": triggers, "status": "NO_FLIP",
                "message": "لا يوجد انعكاس", "new_levels": None}




    if total_score >= 65:
        status = "STRONG_FLIP"; msg = f"🚨 إشارة {flip_signal} مستقلة قوية"
    elif total_score >= 42:
        status = "POSSIBLE_FLIP"; msg = f"⚠️ إشارة {flip_signal} مستقلة محتملة"
    else:
        status = "WEAK_FLIP"; msg = f"💡 إشارة {flip_signal} مستقلة أولية"




    new_levels = None
    try:
        new_levels = calculate_ict_sl_tp(df, flip_signal, current_price, profile)
    except Exception: pass




    return {"flip_signal": flip_signal, "confidence": total_score,
            "triggers": triggers, "status": status,
            "message": msg, "new_levels": new_levels}








def flip_raw_to_pct(raw_score):
    return round(clamp(50 + (raw_score - 22) * 45 / 78, 50, 95), 1)








# ============================================================
# ENTRY CONFIRMATION
# ============================================================




def entry_confirmation_score(df, direction, levels, pair_name):
    if df is None or len(df) < 50: return None
    last = df.iloc[-1]
    prev = df.iloc[-2] if len(df) >= 2 else last
    atr = safe_float(last.get("atr"), 0)
    if atr <= 0: return None




    checks = []; total = 0




    if direction == "BUY":
        candle_ok = float(last["close"]) > float(last["open"]) and \
                    float(last["close"]) > float(prev["close"])
    else:
        candle_ok = float(last["close"]) < float(last["open"]) and \
                    float(last["close"]) < float(prev["close"])
    if candle_ok:
        checks.append({"name": "شمعة مؤكدة", "pass": True, "score": 15, "icon": "🕯️"}); total += 15
    else:
        checks.append({"name": "شمعة غير مؤكدة", "pass": False, "score": 0, "icon": "🕯️"})




    s_ = structure_state(df)
    struct_ok = (direction == "BUY" and s_["bullish"]) or (direction == "SELL" and s_["bearish"])
    if struct_ok:
        checks.append({"name": "الهيكل يدعم", "pass": True, "score": 15, "icon": "🏗️"}); total += 15
    else:
        checks.append({"name": "الهيكل ضد", "pass": False, "score": 0, "icon": "🏗️"})




    vol_avg = df["volume"].rolling(20).mean().iloc[-1]
    vol_now = safe_float(last.get("volume"), 0)
    if vol_avg > 0 and vol_now > vol_avg * 1.15:
        checks.append({"name": "فوليوم قوي", "pass": True, "score": 10, "icon": "📊"}); total += 10
    elif vol_avg > 0 and vol_now > vol_avg:
        checks.append({"name": "فوليوم عادي", "pass": True, "score": 5, "icon": "📊"}); total += 5
    else:
        checks.append({"name": "فوليوم ضعيف", "pass": False, "score": 0, "icon": "📊"})




    rsi = safe_float(last.get("rsi"), 50)
    macd_ok = (direction == "BUY" and last["macd_histogram"] > 0) or \
              (direction == "SELL" and last["macd_histogram"] < 0)
    rsi_ok = (direction == "BUY" and 50 <= rsi <= 72) or (direction == "SELL" and 28 <= rsi <= 50)
    if macd_ok and rsi_ok:
        checks.append({"name": "زخم متوافق", "pass": True, "score": 10, "icon": "⚡"}); total += 10
    elif macd_ok or rsi_ok:
        checks.append({"name": "زخم جزئي", "pass": True, "score": 5, "icon": "⚡"}); total += 5
    else:
        checks.append({"name": "زخم ضد", "pass": False, "score": 0, "icon": "⚡"})




    ema20 = safe_float(last.get("ema20"), 0)
    if ema20 > 0:
        dist = abs(float(last["close"]) - ema20) / atr
        if dist < 1.5:
            checks.append({"name": "قريب من EMA20", "pass": True, "score": 10, "icon": "📍"}); total += 10
        elif dist < 2.5:
            checks.append({"name": "متوسط البعد", "pass": True, "score": 5, "icon": "📍"}); total += 5
        else:
            checks.append({"name": "Overextended", "pass": False, "score": 0, "icon": "📍"})
    else:
        checks.append({"name": "EMA20 غير متاح", "pass": False, "score": 0, "icon": "📍"})




    h = datetime.now(timezone.utc).hour
    asset = asset_type_from_name(pair_name)
    active = (7 <= h <= 21) or asset == "crypto"
    if active:
        checks.append({"name": "جلسة نشطة", "pass": True, "score": 5, "icon": "🕐"}); total += 5
    else:
        checks.append({"name": "خارج الجلسات", "pass": False, "score": 0, "icon": "🕐"})




    dv = detect_divergence(df)
    div_ok = (direction == "BUY" and dv != "BEARISH") or (direction == "SELL" and dv != "BULLISH")
    if div_ok:
        checks.append({"name": "لا Divergence ضد", "pass": True, "score": 10, "icon": "🔄"}); total += 10
    else:
        checks.append({"name": "Divergence ضد", "pass": False, "score": 0, "icon": "🔄"})




    vwap = safe_float(last.get("vwap"), 0)
    if vwap > 0:
        vwap_ok = (direction == "BUY" and last["close"] > vwap) or \
                  (direction == "SELL" and last["close"] < vwap)
        if vwap_ok:
            checks.append({"name": "VWAP متوافق", "pass": True, "score": 5, "icon": "📉"}); total += 5
        else:
            checks.append({"name": "VWAP ضد", "pass": False, "score": 0, "icon": "📉"})
    else:
        checks.append({"name": "VWAP غير متاح", "pass": False, "score": 0, "icon": "📉"})




    bos_ok = False
    try:
        if direction == "BUY" and "bos_bullish" in df.columns:
            bos_ok = bool(df["bos_bullish"].iloc[-5:].any())
        elif direction == "SELL" and "bos_bearish" in df.columns:
            bos_ok = bool(df["bos_bearish"].iloc[-5:].any())
    except Exception: pass
    if bos_ok:
        checks.append({"name": "BOS حديث", "pass": True, "score": 10, "icon": "🔓"}); total += 10
    else:
        checks.append({"name": "لا BOS حديث", "pass": False, "score": 0, "icon": "🔓"})




    zone_ok = False
    if direction == "BUY":
        if safe_bool(last.get("in_discount")): zone_ok = True
        elif safe_bool(last.get("fvg_bullish")) or safe_bool(last.get("order_block_bullish")):
            zone_ok = True
    else:
        if safe_bool(last.get("in_premium")): zone_ok = True
        elif safe_bool(last.get("fvg_bearish")) or safe_bool(last.get("order_block_bearish")):
            zone_ok = True
    if zone_ok:
        checks.append({"name": "منطقة دخول ممتازة", "pass": True, "score": 10, "icon": "🎯"}); total += 10
    else:
        checks.append({"name": "منطقة دخول متباعدة", "pass": True, "score": 3, "icon": "🎯"}); total += 3




    final_total = max(0, min(total, 100))




    enter_thr = int(MIN_EMIT_CONFIDENCE)
    retr_thr  = max(55, enter_thr - 15)
    close_thr = max(35, enter_thr - 35)




    if final_total >= enter_thr:
        verdict = "ENTER_NOW"; vtext = "🟢 ادخل الآن"; vcolor = "#7cd4a0"
    elif final_total >= retr_thr:
        verdict = "WAIT_RETRACE"; vtext = "🟡 انتظر ارتداد"; vcolor = "#f5c87a"
    elif final_total >= close_thr:
        verdict = "WAIT_CLOSE"; vtext = "🟠 انتظر إغلاق الشمعة"; vcolor = "#f5a87a"
    else:
        verdict = "NO_ENTRY"; vtext = "🔴 لا تدخل الآن"; vcolor = "#f57a7a"




    return {"score": final_total, "raw_score": total,
            "verdict": verdict, "verdict_text": vtext,
            "verdict_color": vcolor, "checks": checks}








def compute_flip_grade(conf_pct, ec_score):
    if conf_pct >= A_PLUS_MIN and ec_score >= 80: return "A+"
    if conf_pct >= A_MIN and ec_score >= MIN_EMIT_CONFIDENCE: return "A"
    if conf_pct >= B_MIN and ec_score >= (MIN_EMIT_CONFIDENCE - 5): return "B"
    if conf_pct >= C_MIN and ec_score >= 50: return "C"
    return "WAIT"








def passes_confidence_gate(signal_conf, entry_score=None):
    if signal_conf < MIN_EMIT_CONFIDENCE:
        return False, f"الثقة {signal_conf:.1f}% < {MIN_EMIT_CONFIDENCE:.0f}%"
    if entry_score is not None and entry_score < MIN_EMIT_CONFIDENCE:
        return False, f"التأكيد {entry_score:.0f}/100 < {MIN_EMIT_CONFIDENCE:.0f}"
    return True, ""









def build_full_analysis_audit(df, signal_result, mtf_details=None, filters=None,
                             smc_setup=None, levels=None, pair_name=""):
    """Transparent audit of which analysis families produced usable data."""
    mtf_details = mtf_details or {}
    filters = filters or {}
    smc_setup = smc_setup or {}
    levels = levels or {}

    def present_columns(cols):
        if df is None or not all(c in df.columns for c in cols):
            return False
        try:
            return all(pd.notna(df.iloc[-1][c]) for c in cols)
        except Exception:
            return False

    technical_groups = {
        "Trend / EMA": {"columns": ["ema20", "ema50", "ema200"]},
        "Momentum (RSI/MACD)": {"columns": ["rsi", "macd", "macd_signal", "macd_histogram"]},
        "Volatility (ATR/BB)": {"columns": ["atr", "bb_upper", "bb_lower"]},
        "Volume / VWAP / CMF": {"columns": ["vwap", "chaikin_mf", "volume"]},
        "Market structure": {"columns": ["swing_high", "swing_low", "bos_bullish", "bos_bearish",
                                          "mss_bullish", "mss_bearish"]},
        "SMC liquidity / zones": {"columns": ["liquidity_sweep_bullish", "liquidity_sweep_bearish",
                                               "fvg_bullish", "fvg_bearish",
                                               "order_block_bullish", "order_block_bearish"]},
        "Premium / Discount": {"columns": ["in_premium", "in_discount"]},
        "Divergence": {"available": df is not None and len(df) >= 30},
        "Candle confirmation": {"available": signal_result.get("confirmation_score") is not None},
        "Technical Levels (Pivot/Fib/SR)": {"available": bool(levels and levels.get("sources"))},
    }
    technical = {}
    for name, spec in technical_groups.items():
        ok = spec.get("available", present_columns(spec.get("columns", [])))
        _detail = ("تم فحصها؛ لا توجد إشارة Divergence" if name == "Divergence" and
                   signal_result.get("divergence") is None else
                   "المكونات الحسابية متاحة" if ok else "أعمدة/بيانات غير مكتملة")
        technical[name] = {"status": "AVAILABLE" if ok else "MISSING_DATA",
                           "detail": _detail}

    mtf_items = {}
    for tf, info in mtf_details.items():
        if tf == "consensus":
            continue
        info = info or {}
        mtf_items[tf] = {
            "status": "AVAILABLE" if info.get("available") else "MISSING_DATA",
            "bias": info.get("bias", "UNKNOWN"),
            "source": info.get("source", "—"),
            "data_time": info.get("data_time", "—"),
            "strength": info.get("strength", 0),
        }
    mtf_available = sum(v["status"] == "AVAILABLE" for v in mtf_items.values())
    mtf_total = len(mtf_items)

    base_ccy, quote_ccy = parse_pair_currencies(pair_name)
    _ccy_data = signal_result.get("currency_strength_data") or {}
    _rates_applicable = base_ccy in CENTRAL_BANK_RATES and quote_ccy in CENTRAL_BANK_RATES
    _strength_applicable = base_ccy in _ccy_data and quote_ccy in _ccy_data
    _is_gold = "GOLD" in str(pair_name).upper() or "XAU" in str(pair_name).upper()
    _ml_status = signal_result.get("ml_status", "no_model")
    context_states = {
        "DXY Context": ("AVAILABLE" if signal_result.get("dxy_bias") not in (None, "UNKNOWN") else "UNAVAILABLE",
                        str(signal_result.get("dxy_bias", "—"))),
        "Currency Strength": ("AVAILABLE" if _strength_applicable and
                             any(np.isfinite(safe_float(v, np.nan)) for v in
                                 [_ccy_data.get(base_ccy), _ccy_data.get(quote_ccy)])
                             else "UNAVAILABLE_OR_NOT_APPLICABLE",
                            f"{base_ccy}/{quote_ccy}"),
        "Interest Rate Differential": ("AVAILABLE" if _rates_applicable else "NOT_APPLICABLE",
                                      f"فرق المعدلات: {signal_result.get('rate_diff', '—')}"),
        "Risk Sentiment": ("AVAILABLE" if signal_result.get("risk_data") and
                           signal_result["risk_data"].get("vix") is not None else "UNAVAILABLE",
                           str((signal_result.get("risk_data") or {}).get("msg", "VIX غير متاح"))),
        "Bond Yields": ("AVAILABLE" if signal_result.get("bond_data") and
                        signal_result["bond_data"].get("us10y") is not None else "UNAVAILABLE",
                        str((signal_result.get("bond_data") or {}).get("us10y_trend", "غير متاح"))),
        "Retail Sentiment": ("AVAILABLE" if signal_result.get("sentiment_data") and
                             "غير كافية" not in str(signal_result["sentiment_data"].get("msg",""))
                             else "UNAVAILABLE",
                            str((signal_result.get("sentiment_data") or {}).get("msg", "—"))),
        "Gold/DXY Correlation": ("AVAILABLE" if signal_result.get("gold_corr") is not None else
                                 "UNAVAILABLE" if _is_gold else "NOT_APPLICABLE",
                                str(signal_result.get("gold_corr", "لا ينطبق"))),
        "Divergence": ("AVAILABLE" if signal_result.get("divergence") is not None else "NO_SIGNAL",
                      str(signal_result.get("divergence", "لم يظهر تضارب"))),
        "Fundamental Score": ("AVAILABLE" if signal_result.get("fund_buy") is not None and
                              signal_result.get("fund_sell") is not None else "UNAVAILABLE",
                             f"BUY {signal_result.get('fund_buy', '—')} / SELL {signal_result.get('fund_sell', '—')}"),
        "Machine Learning": ("AVAILABLE" if _ml_status == "applied" else "OPTIONAL_NOT_ACTIVE",
                            str(_ml_status)),
    }
    context = {k: {"status": status, "detail": detail}
               for k, (status, detail) in context_states.items()}

    timing = {}
    for name, info in filters.items():
        timing[name] = {"status": "PASS" if info.get("pass") else "BLOCK/CAUTION",
                        "detail": info.get("msg", "—")}
    time_filter_names = {"Session", "Kill Zone", "News Window", "Market Open"}
    time_items = {k:v for k,v in timing.items() if k in time_filter_names}
    timing_count = sum(1 for v in time_items.values() if v["status"] == "PASS")
    timing_total = len(time_items)
    timing_score = round(100 * timing_count / timing_total, 1) if timing_total else None

    smc_tools = {
        "Sequential Setup Engine": {"status": smc_setup.get("state", "UNKNOWN"),
                                    "detail": smc_setup.get("label", "—")},
        "SMC Quality": {"status": "AVAILABLE", "detail": "تقييم العناصر البنيوية"},
    }
    smc_score, smc_reasons = smc_quality(df) if df is not None else (0.0, [])
    risk = {
        "SL/TP Levels": {"status": "VALID" if levels else "UNAVAILABLE",
                         "detail": "مستويات صالحة" if levels else "لم يتم إنشاء مستويات"},
        "Entry Confirmation": {"status": "AVAILABLE",
                                "detail": f"{signal_result.get('confirmation_score', 0):.1f}/100"},
        "Execution Gate": {"status": signal_result.get("execution_status", "UNKNOWN"),
                           "detail": signal_result.get("execution_reason", "—")},
    }

    # Coverage reports availability, not bullish/bearish agreement. Missing/not-applicable
    # tools are explicitly disclosed instead of being treated as positive evidence.
    sections = {
        "technical": technical,
        "mtf": mtf_items,
        "context": context,
        "timing": timing,
        "smc": smc_tools,
        "risk_execution": risk,
    }
    counts = {}
    for section, items in sections.items():
        if section == "mtf":
            counts[section] = {"available": mtf_available, "total": mtf_total}
        elif section == "timing":
            counts[section] = {"available": len(items), "total": len(items)}
        else:
            vals = list(items.values())
            unavailable_states = {"MISSING_DATA", "UNAVAILABLE", "UNAVAILABLE_OR_NOT_APPLICABLE",
                                  "UNKNOWN", "INSUFFICIENT_DATA", "—"}
            excluded_states = {"NOT_APPLICABLE", "OPTIONAL_NOT_ACTIVE"}
            counts[section] = {
                "available": sum(v.get("status") not in unavailable_states | excluded_states
                                for v in vals),
                "total": sum(v.get("status") not in excluded_states for v in vals)}
    total_avail = sum(v["available"] for v in counts.values())
    total_items = sum(v["total"] for v in counts.values())
    completeness = round(100 * total_avail / total_items, 1) if total_items else 0.0
    return {
        "sections": sections, "counts": counts, "completeness": completeness,
        "smc_quality": smc_score, "smc_quality_reasons": smc_reasons,
        "mtf_available": mtf_available, "mtf_total": mtf_total,
        "temporal_score": timing_score,
    }


def generate_signal(df, current_price, pair_name, symbol,
                    news_block=False, skip_external_filters=False,
                    precomputed=None, strict_soft=False):
    profile = profile_for(pair_name); profile_key = get_asset_profile(pair_name)
    _required = {"ema20","ema50","ema200","rsi","atr","swing_high",
                 "bos_bullish","vwap","bb_upper"}
    if not _required.issubset(df.columns):
        df = build_features(df, profile)




    if precomputed is None:
        mtf, mtfc, mtfd = get_mtf_analysis(symbol, pair_name)
        wk, _ = weekly_bias(symbol, pair_name)
        dxy, _, _ = get_dxy_context()
        gc = get_gold_dxy_correlation() if ("Gold" in pair_name or "XAU" in pair_name.upper()) else None
        ccs = get_currency_strength_matrix()
        st.session_state["_ccy_strength_cache"] = ccs
        rd, _ = get_interest_rate_differential(pair_name)
        rk = get_risk_sentiment(); bd = get_bond_yields(); sent = None
    else:
        mtf = precomputed.get("mtf_bias","NEUTRAL"); mtfc = precomputed.get("mtf_conf", 50.0)
        mtfd = precomputed.get("mtf_details", {}); wk = precomputed.get("weekly_bias","NEUTRAL")
        dxy = precomputed.get("dxy_bias","NEUTRAL"); gc = precomputed.get("gold_corr")
        ccs = precomputed.get("ccy_strength"); rd = precomputed.get("rate_diff", 0.0)
        rk = precomputed.get("risk"); bd = precomputed.get("bonds"); sent = precomputed.get("sentiment")




    sc = directional_score(df, pair_name, symbol, dxy_bias=dxy, gold_corr=gc,
                          ccy_strength=ccs, rate_diff=rd, risk=rk, bonds=bd)
    pa_result = price_action_engine(df)
    smc_setup = smc_setup_engine(df, lookback=40)
    # Reversal opportunity path: a confirmed local rejection can trade against HTF
    # bias without requiring the entire five-stage SMC sequence to be complete.
    _pa_dir = pa_result.get("direction", "NEUTRAL")
    _pa_patterns = {str(v).upper() for v in pa_result.get("patterns", [])}
    _reversal_patterns = {"BULLISH_ENGULFING", "BEARISH_ENGULFING",
                          "BULLISH_PIN_BAR", "BEARISH_PIN_BAR",
                          "HAMMER", "SHOOTING_STAR"}
    _reversal_smc_support = (
        smc_setup.get("direction") == _pa_dir and
        (bool(smc_setup.get("sweep")) or bool(smc_setup.get("displacement")))
    )
    _reversal_pa_support = (
        _pa_dir in ("BUY", "SELL") and
        pa_result.get("candle_quality", 0) >= 55 and
        bool(_pa_patterns & _reversal_patterns)
    )
    reversal_opportunity = bool(_reversal_pa_support and
                               (_reversal_smc_support or pa_result.get("confidence", 0) >= 40))
    unified = unified_intelligence_engine(sc["buy"], sc["sell"], pa_result, smc_setup)
    if sent is None: sent = estimate_retail_sentiment(df, profile)

    buy, sell = unified["buy_score"], unified["sell_score"]
    if mtf == "BULLISH": buy += 8; sell -= 4
    elif mtf == "BEARISH": sell += 8; buy -= 4
    if wk == "BULLISH": buy += 5; sell -= 3
    elif wk == "BEARISH": sell += 5; buy -= 3
    buy, sell = clamp(buy, 0, 100), clamp(sell, 0, 100)
    gap = abs(buy - sell)
    cand_dir = "BUY" if buy > sell else "SELL"
    smsg = ""
    if gap >= MIN_SIGNAL_GAP:
        sb, smsg = get_sentiment_bias_for_signal(sent, cand_dir)
        if sb != 0:
            if cand_dir == "BUY":
                buy = clamp(buy + sb, 0, 100)
            else:
                sell = clamp(sell + sb, 0, 100)
            if cand_dir == "BUY" and buy <= sell: buy = sell + 1.0
            if cand_dir == "SELL" and sell <= buy: sell = buy + 1.0
            gap = abs(buy - sell)
    signal = "WAIT" if gap < MIN_SIGNAL_GAP else ("BUY" if buy > sell else "SELL")




    l = df.iloc[-1]
    mc = False
    if safe_bool(l.get("mss_bullish")) and sell > buy: mc = True
    if safe_bool(l.get("mss_bearish")) and buy > sell: mc = True
    if unified.get("hard_conflict"): mc = True
    r = safe_float(l.get("rsi"), 50); reg = sc["regime"]
    if reg == "RANGE":
        if signal == "BUY" and r > profile["rsi_ob"] and not safe_bool(l.get("mss_bullish")):
            buy = max(0, buy - 5)
        if signal == "SELL" and r < profile["rsi_os"] and not safe_bool(l.get("mss_bearish")):
            sell = max(0, sell - 5)
    conf = clamp(50 + abs(buy-sell)*0.75 + max(0, max(buy,sell)-60)*0.25, 50, 95)
    sp = []
    if signal in ("BUY","SELL") and mtf != "NEUTRAL":
        if (signal == "BUY" and mtf != "BULLISH") or (signal == "SELL" and mtf != "BEARISH"):
            sp.append(("MTF ضد", PENALTY_MTF_AGAINST))
    if signal in ("BUY","SELL") and wk != "NEUTRAL":
        if (signal == "BUY" and wk != "BULLISH") or (signal == "SELL" and wk != "BEARISH"):
            sp.append(("Weekly ضد", PENALTY_WEEKLY_AGAINST))
    if signal in ("BUY","SELL") and sc["regime"] in ("RANGE","COMPRESSION"):
        sp.append((f"Regime {sc['regime']}", PENALTY_RANGE_REGIME))
    if signal in ("BUY","SELL"):
        an = safe_float(l.get("atr"), 0)
        if an > 0:
            bd_ = abs(float(l["close"]) - float(l["open"]))
            if bd_ < 0.50*an: sp.append(("شمعة ضعيفة", PENALTY_WEAK_CANDLE))
            elif signal == "BUY" and l["close"] < l["open"]:
                sp.append(("شمعة ضد", PENALTY_WEAK_CANDLE))
            elif signal == "SELL" and l["close"] > l["open"]:
                sp.append(("شمعة ضد", PENALTY_WEAK_CANDLE))
    if mc and signal in ("BUY","SELL"): sp.append(("MSS Conflict", 8))
    cand = signal if signal in ("BUY","SELL") else ("BUY" if buy > sell else "SELL")
    # Build Volume Profile from M15 bars (tick-volume proxy is explicitly labeled for spot FX).
    vp_frame, vp_source = get_timeframe_data_with_source(symbol, "30d", "15m")
    volume_profile = calculate_volume_profile(vp_frame)
    if volume_profile.get("available"):
        volume_profile["data_source"] = vp_source
    vp_pass, vp_message = evaluate_volume_profile_confluence(
        volume_profile, cand, current_price, safe_float(df.iloc[-1].get("atr"), np.nan))
    # VP is an explicit confluence component, not a substitute for SMC confirmation.
    if cand == "BUY" and vp_pass:
        buy = clamp(buy + 5.0, 0, 100)
    elif cand == "SELL" and vp_pass:
        sell = clamp(sell + 5.0, 0, 100)
    mtf_guard_pass, mtf_guard_message = mtf_directional_guard(
        cand, mtfd, smc_setup=smc_setup, pa_result=pa_result)
    if reversal_opportunity and pa_result.get("direction") == cand:
        mtf_guard_pass = True
        mtf_guard_message = "REVERSAL OPPORTUNITY: تأكيد برايس أكشن واضح؛ السماح بفرصة عكس اتجاه الفريمات العليا بحجم مخاطرة منضبط"
    if signal in ("BUY", "SELL") and not mtf_guard_pass:
        signal = "WAIT"
        conf = 0.0
        br_ = mtf_guard_message
    entry_checklist = entry_checklist_engine(df, cand, pa_result, smc_setup, mtf, wk)
    if signal in ("BUY","SELL") and not entry_checklist.get("passed",False) and not (
        reversal_opportunity and pa_result.get("direction") == cand
    ):
        signal = "WAIT"; conf = 0.0
    elif reversal_opportunity and pa_result.get("direction") == cand:
        entry_checklist["reversal_exception"] = True
        entry_checklist["reasons"] = list(entry_checklist.get("reasons", [])) + [
            "استثناء ارتداد: شمعة انعكاس مؤكدة مدعومة بسياق SMC/قوة برايس أكشن"
        ]
    lv = calculate_ict_sl_tp(df, cand, current_price, profile)
    rok, rmsg = validate_levels(cand, lv, profile) if lv else (False, "")
    if signal in ("BUY","SELL") and not rok: signal = "WAIT"; conf = 0
    pil = sc["pillars"]; wc = weighted_confluence(pil, cand)
    co, cs, cr, cbl = confirmation_gate(df, cand, pil, sc["regime"], mtf, mtfc, profile, wk)
    if reversal_opportunity and pa_result.get("direction") == cand:
        co = True
        cs = max(cs, 65.0)
        cr = list(cr) + ["Reversal path: شمعة انعكاس مؤكدة + برايس أكشن/SMC"]
        cbl = [x for x in cbl if x not in ("MTF ضد الاتجاه", "Regime غير متوافق", "Weekly ضد الاتجاه")]
    flt = {}
    flt["MTF Directional Guard"] = {"pass": mtf_guard_pass, "msg": mtf_guard_message}
    flt["MSS Conflict"] = {"pass": not mc,
        "msg": "MSS معاكس" if mc else "MSS متوافق"}
    ap = True; br_ = ""
    flt["Volume Profile"] = {"pass": bool(vp_pass), "msg": vp_message,
                              "profile": {k: volume_profile.get(k) for k in ("poc","vah","val","source","data_source")}}
    if not vp_pass and not skip_external_filters:
        ap = False; br_ = vp_message
    flt["Entry Checklist"] = {"pass": entry_checklist.get("passed",False),
        "msg": ("4/4 شروط الدخول مكتملة" if entry_checklist.get("passed") else "ناقص: " + "؛ ".join(entry_checklist.get("reasons",[])))}
    if signal in ("BUY","SELL") and not entry_checklist.get("passed",False) and not (
        reversal_opportunity and pa_result.get("direction") == cand
    ):
        ap = False; br_ = "Entry Checklist: " + "؛ ".join(entry_checklist.get("reasons",[]))
    efn = ["HTF Zone", "LTF Trigger", "Session", "Volatility",
           "Kill Zone","OTE","Displacement","News Window"]
    execution_setup_type = "UNCLASSIFIED"
    valid_reversal_path = False
    valid_breakout_path = False
    location_plan = None
    if skip_external_filters:
        for n in efn: flt[n] = {"pass": True, "msg": "Backtest"}
        ntb = False
    else:
        ho, hm, hz, htf_level_meta = htf_zone_filter(symbol, cand, profile_key)
        location_plan = build_location_execution_plan(symbol, cand, hz, htf_level_meta, profile_key)
        htf_decision = evaluate_htf_discount_exception(cand, ho, hm, hz, smc_setup, entry_checklist, lv, rok)
        if reversal_opportunity and pa_result.get("direction") == cand and hz in ("NEAR_SUPPORT", "NEAR_RESISTANCE", "PREMIUM", "DISCOUNT"):
            htf_decision.update(allowed=True, exception=True, status="REVERSAL_LOCATION_PASS",
                message=f"فرصة ارتداد {cand}: تأكيد برايس أكشن عند منطقة HTF؛ لا يتم رفضها لمجرد قرب الدعم/المقاومة أو Premium/Discount")
        # Classify the setup by LOCATION, not by a bullish/bearish candle alone.
        # A BUY reversal belongs at support/discount; a SELL reversal at resistance/premium.
        reversal_location_ok = ((cand == "BUY" and hz in ("NEAR_SUPPORT", "DISCOUNT")) or
                                (cand == "SELL" and hz in ("NEAR_RESISTANCE", "PREMIUM")))
        valid_reversal_path = bool(reversal_opportunity and pa_result.get("direction") == cand and reversal_location_ok)
        opposing_location = ((cand == "BUY" and hz == "NEAR_RESISTANCE") or
                             (cand == "SELL" and hz == "NEAR_SUPPORT"))
        valid_breakout_path = bool(opposing_location and location_plan.get("rejection_confirmed"))
        if valid_reversal_path:
            execution_setup_type = "REVERSAL"
            htf_decision.update(allowed=True, exception=True, status="CONFIRMED_REVERSAL_LOCATION",
                message=f"REVERSAL {cand}: ارتداد مؤكد في موقع مناسب؛ استثناء موقع الارتداد مُفعّل")
            ho = True; hm = htf_decision["message"]
            if not entry_checklist.get("passed", False):
                # Reversal may omit the pullback leg only; trend/momentum/trigger must pass.
                _rev_checks = entry_checklist.get("checks", {})
                _rev_required = all(bool(_rev_checks.get(k, {}).get("pass", False)) for k in ("momentum", "trigger"))
                if not _rev_required:
                    valid_reversal_path = False
                    ap = False; br_ = "REVERSAL_BLOCKED: momentum/trigger confirmation missing"
                else:
                    entry_checklist["reversal_exception"] = True
                    entry_checklist["reasons"] = list(entry_checklist.get("reasons", [])) + ["استثناء ارتداد: تم تجاوز شرط الرجوع فقط مع بقاء الزخم والمحفز إلزاميين"]
        elif opposing_location:
            execution_setup_type = "BREAKOUT"
            if valid_breakout_path:
                hm = "BREAKOUT: كسر + إعادة اختبار + رفض سعري مؤكّد على M5"
                ho = True
            else:
                ho = False
                hm = "BREAKOUT WAIT: لا دخول قبل كسر المستوى وإعادة اختباره وظهور رفض سعري على M5"
                ap = False; br_ = hm
        else:
            execution_setup_type = "CONTINUATION"
        flt["HTF Zone"] = {"pass": ho, "msg": hm, "zone": hz,
                            "exception": htf_decision["exception"], "status": htf_decision["status"],
                            "level_meta": htf_level_meta, "location_plan": location_plan,
                            "direction_candidate": cand, "direction_supported": True}
        if not ho: ap = False; br_ = hm
        elif htf_decision["exception"]: sp.append(("HTF Discount Exception", 4))
        lo_, lm = ltf_entry_trigger(symbol, cand, profile_key)
        if reversal_opportunity and pa_result.get("direction") == cand:
            lo_, lm = True, "تم اعتماد شمعة ارتداد مؤكدة على إطار التحليل مع دعم SMC/PA"
        flt["LTF Trigger"] = {"pass": lo_, "msg": lm}
        if not lo_:
            ap = False
            br_ = br_ or lm
            sp.append(("LTF", 6))
        _strict_session = (profile_key == "crypto")
        so, sm, sl_ = session_filter(pair_name, strict=_strict_session)
        if not so and MODE != "strict":
            so = True; sm += " (relaxed)"
        flt["Session"] = {"pass": so, "msg": sm, "label": sl_}
        if not so: sp.append(("Session", 5))
        vo, vm, vl = volatility_regime_filter(df)
        flt["Volatility"] = {"pass": vo, "msg": vm, "label": vl}
        if not vo:
            if vl == "CHAOS": ap = False; br_ = br_ or vm
            else: sp.append(("Volatility", 6))
        ko, km = in_kill_zone(asset_type_from_name(pair_name))
        flt["Kill Zone"] = {"pass": ko, "msg": km}
        if not ko and MODE == "strict": sp.append(("KZ", 3))
        oo, om = ote_filter(df, cand)
        flt["OTE"] = {"pass": oo, "msg": om}
        if not oo and MODE == "strict": sp.append(("OTE", 5))
        do, dm = displacement_check(df, cand)
        flt["Displacement"] = {"pass": do, "msg": dm}
        if not do: sp.append(("Disp", 4))
        ntb, ntm = news_time_block(st.session_state.get("economic_events") or [], pair_name)
        # News timing is displayed for the trader's manual review; it does not block signals.
        flt["News Window"] = {"pass": True, "msg": (ntm or "لا خبر") + " — متابعة يدوية، لا يمنع الإشارة"}
    if skip_external_filters:
        execution_setup_type = "BACKTEST"
    mo, mm = is_market_open(pair_name)
    flt["Market Open"] = {"pass": mo, "msg": mm}
    if not mo and not skip_external_filters: ap = False; br_ = br_ or mm
    wo = (wk == "NEUTRAL" or (cand == "BUY" and wk == "BULLISH") or
          (cand == "SELL" and wk == "BEARISH"))
    flt["Weekly Bias"] = {"pass": wo, "msg": f"Weekly: {wk}"}
    flt["Confluence"] = {"pass": wc >= 25, "msg": f"Confluence: {wc:.0f}/100 (حد أدنى للتنفيذ 25)"}
    if not skip_external_filters and wc < 25:
        ap = False
        br_ = br_ or f"Confluence ضعيف ({wc:.0f}/100 < 25)"
    rc = conf
    pt, ap2 = compute_soft_penalty(sp, strict=True)
    ec = clamp(rc - pt, 0, 95)
    mlp = st.session_state.get("ml_model"); mlprob = None; mlstat = "no_model"
    if mlp and signal in ("BUY","SELL"):
        rfm = {"pillars": pil, "mtf_conf": mtfc, "confirmation_score": cs,
               "raw_confidence": rc, "regime": sc["regime"], "mtf_bias": mtf,
               "weekly_bias": wk, "fund_buy": sc.get("fund_buy", 0),
               "fund_sell": sc.get("fund_sell", 0), "df": df}
        ec, mlprob, mlstat = ml_adjusted_confidence(rfm, signal, mlp)
        ec = clamp(ec, 0, 99)




    cs_a_plus = _p["cs_a_plus"]
    cs_a = _p["cs_a"]
    cs_b = _p["cs_b"]
    cs_c = _p["cs_c"]




    if ec >= A_PLUS_MIN and cs >= cs_a_plus: tg = "A+"
    elif ec >= A_MIN and cs >= cs_a: tg = "A"
    elif ec >= B_MIN and cs >= cs_b: tg = "B"
    elif ec >= C_MIN and cs >= cs_c: tg = "C"
    else: tg = "WAIT"




    if skip_external_filters:
        if signal == "WAIT": es, er = "WAIT", (br_ if "Entry Checklist" in br_ else "Signal WAIT")
        elif not ap: es, er = "BLOCKED", f"Hard Gate: {br_}"
        elif tg in ("A+","A","B"): es, er = "EXECUTE", f"{tg} PASS (backtest)"
        elif tg == "C": es, er = "WATCH", "C مراقبة"
        else: es, er = "WAIT", "لا اجتياز"
    else:
        if signal == "WAIT":
            es, er = "WAIT", (br_ if "Entry Checklist" in br_ else "Signal WAIT")
        elif not ap:
            es, er = "BLOCKED", f"Hard Gate: {br_}"
        elif ec < MIN_EMIT_CONFIDENCE:
            es, er = "WAIT", f"🔒 الثقة {ec:.1f}% < {MIN_EMIT_CONFIDENCE:.0f}%"
        elif cs < MIN_EMIT_CONFIDENCE:
            es, er = "WAIT", f"🔒 التأكيد {cs:.1f}/100 < {MIN_EMIT_CONFIDENCE:.0f}"
        elif tg == "A+":
            es, er = "EXECUTE", f"🚦 A+ (Conf {ec:.0f}% / Confirm {cs:.0f})"
        elif tg == "A":
            es, er = "EXECUTE", f"🚦 A (Conf {ec:.0f}% / Confirm {cs:.0f})"
        elif tg == "B":
            es, er = "EXECUTE", f"🟢 B (Conf {ec:.0f}% / Confirm {cs:.0f})"
        else:
            es, er = "WAIT", "لا اجتياز"
    # Single source of truth: EXECUTE is impossible when any required execution
    # condition is blocked, even if a score/grade elsewhere looks strong.
    if es == "EXECUTE":
        _location_ok = (execution_setup_type not in ("BREAKOUT",) or valid_breakout_path)
        _checklist_ok = bool(entry_checklist.get("passed", False) or valid_reversal_path)
        _levels_ok = bool(rok and lv and safe_float(lv.get("stop_loss"), np.nan) > 0)
        if signal not in ("BUY", "SELL") or not ap or not _location_ok or not _checklist_ok or not _levels_ok:
            es = "WAIT"
            _why = br_ or ("خطة الموقع لم تتأكد" if not _location_ok else "شروط الدخول/المستويات غير مكتملة")
            er = "UNIFIED EXECUTION GATE: " + _why
    candidate_confidence = ec
    candidate_direction = cand
    # Preserve BUY/SELL as an analytical candidate when a shared gate blocks execution.
    # execution_status remains the authoritative execution state; this is not an order.
    conf = ec
    adv = ", ".join(f"{n}({p})" for n,p in sp) or "None"
    analysis_audit = build_full_analysis_audit(
        df, {"divergence": sc.get("divergence"), "confirmation_score": cs,
             "dxy_bias": sc.get("dxy_bias"), "rate_diff": rd,
             "sentiment_data": sent, "risk_data": rk, "bond_data": bd,
             "fund_buy": sc.get("fund_buy"), "fund_sell": sc.get("fund_sell"),
             "currency_strength_data": ccs, "gold_corr": gc, "ml_status": mlstat,
             "execution_status": es, "execution_reason": er},
        mtf_details=mtfd, filters=flt, smc_setup=smc_setup, levels=lv if rok else None,
        pair_name=pair_name)
    diagnostic_reasons = []
    for _fname, _fdata in flt.items():
        if isinstance(_fdata, dict) and not _fdata.get("pass", True):
            diagnostic_reasons.append(f"{_fname}: {_fdata.get('msg', 'لم يجتز')}")
    _rr2_diag = safe_float((lv or {}).get("risk_reward_2"), np.nan)
    if np.isfinite(_rr2_diag) and _rr2_diag < 1.80:
        diagnostic_reasons.append(f"RR TP2 أقل من 1.80 ({_rr2_diag:.2f})")
    _smc_dir = smc_setup.get("direction", "NEUTRAL")
    _smc_state = smc_setup.get("state", "NO_SETUP")
    if cand in ("BUY", "SELL") and _smc_dir in ("BUY", "SELL") and _smc_dir != cand:
        diagnostic_reasons.append(f"SMC اتجاه {_smc_dir} غير مؤكد/مخالف للاتجاه المرشح {cand} — {_smc_state}")
    return {"signal": signal, "confidence": conf, "raw_confidence": rc, "smc_setup": smc_setup,
            "diagnostic_reasons": diagnostic_reasons,
            "smc_direction_interpretation": ("REVERSAL_OPPORTUNITY" if reversal_opportunity and pa_result.get("direction") == cand else ("COUNTER_TREND_OBSERVATION" if _smc_dir in ("BUY","SELL") and _smc_dir != cand and _smc_state != "ENTRY_CONFIRMED" else "ALIGNED_OR_NEUTRAL")),
            "reversal_opportunity": reversal_opportunity,
            "analysis_audit": analysis_audit,
            "analysis_completeness": analysis_audit["completeness"],
            "entry_checklist": entry_checklist,
            "smc_quality_score": analysis_audit["smc_quality"],
            "smc_quality_reasons": analysis_audit["smc_quality_reasons"],
            "mtf_available_count": analysis_audit["mtf_available"],
            "mtf_total_count": analysis_audit["mtf_total"],
            "temporal_score": analysis_audit["temporal_score"],
            "buy_score": buy, "sell_score": sell, "weighted_confluence": wc,
            "price_action": pa_result, "unified_intelligence": unified,
            "pillars": pil, "mtf_bias": mtf, "mtf_conf": mtfc, "mtf_details": mtfd,
            "weekly_bias": wk, "levels": lv if rok else None, "df": df,
            "confirmation_ok": co, "confirmation_score": cs,
            "confirmation_reasons": cr, "confirmation_blockers": cbl,
            "execution_status": es, "execution_reason": er, "trade_grade": tg,
            "execution_setup_type": execution_setup_type,
            "candidate_direction": candidate_direction,
            "candidate_confidence": candidate_confidence,
            "execution_plan": {"setup_type": execution_setup_type, "direction": candidate_direction,
                "entry": safe_float(current_price, np.nan),
                "stop_loss": safe_float((lv or {}).get("stop_loss"), np.nan),
                "take_profit_1": safe_float((lv or {}).get("target1"), np.nan),
                "take_profit_2": safe_float((lv or {}).get("target2"), np.nan),
                "take_profit_3": safe_float((lv or {}).get("target3"), np.nan),
                "status": es, "reason": er},
            "soft_penalties": pt, "soft_advisories": adv,
            "filter_results": flt, "all_filters_passed": ap,
            "filter_block_reason": br_, "regime": sc["regime"],
            "execution_diagnostics": {"direction_candidate": cand,
                "direction_status": "SUPPORTED_CANDIDATE",
                "entry_status": ("BLOCKED_BY_LOCATION" if hz in ("NEAR_SUPPORT", "NEAR_RESISTANCE") and not ho else "OTHER_GATES"),
                "location_plan": location_plan if not skip_external_filters else None},
            "intelligence_conflicts": unified.get("conflicts", []),
            "dxy_bias": sc["dxy_bias"], "usd_msg": sc["usd_msg"],
            "divergence": sc["divergence"], "reasons": sc["reasons"] + cr,
            "fund_details": sc.get("fund_details", []),
            "fund_buy": sc.get("fund_buy", 0), "fund_sell": sc.get("fund_sell", 0),
            "volume_profile": volume_profile, "volume_profile_pass": vp_pass,
            "volume_profile_message": vp_message, "volume_profile_source": vp_source,
            "bond_data": bd, "risk_data": rk, "gold_corr": gc,
            "sentiment_data": sent, "sentiment_msg": smsg,
            "ml_probability": mlprob, "ml_status": mlstat,
            "rate_diff": rd, "pair_name": pair_name}








def target_point_size(pair_name, price=None):
    """Return one platform point for the instrument's quoted precision."""
    name = str(pair_name or "").upper()
    if "GOLD" in name or "XAU" in name:
        return TARGET_POINT_SIZE["gold"]
    if "SILVER" in name or "XAG" in name:
        return TARGET_POINT_SIZE["silver"]
    if "DXY" in name or "DOLLAR INDEX" in name:
        return TARGET_POINT_SIZE["dxy"]
    if any(x in name for x in ("BTC", "BITCOIN", "ETH", "ETHEREUM")):
        return TARGET_POINT_SIZE["crypto"]
    if "JPY" in name:
        return TARGET_POINT_SIZE["jpy"]
    return TARGET_POINT_SIZE["forex"]


def fixed_target_distance(pair_name, points=BASE_TARGET_POINTS, price=None):
    return float(points) * target_point_size(pair_name, price)


def calculate_school_structural_levels(df, direction, entry, atr, school, evidence=None, base_levels=None):
    """Build a school-aware structural stop, then re-anchor targets to the resulting risk."""
    if df is None or len(df) < 10 or direction not in ("BUY", "SELL"):
        return None
    evidence = [str(v) for v in (evidence or [])]
    tail = df.tail(80).copy()
    profile = profile_for("XAU/USD") if False else None  # profile is not needed for the structural calculation
    try:
        swings = find_confirmed_swings(tail, order=3)
    except Exception:
        swings = tail
    is_buy = direction == "BUY"
    sign = 1.0 if is_buy else -1.0
    latest = df.iloc[-1]
    buffer = max(0.12 * atr, entry * 0.00002)
    structural = np.nan
    source = ""

    def last_swing(kind):
        flag = "swing_low" if kind == "low" else "swing_high"
        price_col = "swing_low_price" if kind == "low" else "swing_high_price"
        if flag in swings.columns:
            rows = swings.loc[swings[flag].fillna(False)]
            if len(rows):
                vals = pd.to_numeric(rows[price_col] if price_col in rows else rows["low" if kind == "low" else "high"], errors="coerce").dropna()
                vals = vals[vals < entry] if kind == "low" else vals[vals > entry]
                if len(vals):
                    return float(vals.iloc[-1])
        return np.nan

    # Prefer the invalidation point belonging to the setup's own school.
    if school in ("TRADITIONAL_SUPPORT_BOUNCE", "TRADITIONAL_RESISTANCE_BOUNCE"):
        import re
        pattern = r"(?:Support|Resistance)\s+([-+]?\d*\.?\d+(?:[eE][-+]?\d+)?)"
        vals = []
        for item in evidence:
            m = re.search(pattern, item, re.I)
            if m:
                try: vals.append(float(m.group(1)))
                except Exception: pass
        if vals:
            structural = vals[-1]
            source = "Support/Resistance zone"
        else:
            structural = last_swing("low" if is_buy else "high")
            source = "Nearest confirmed swing (S/R fallback)"
    elif school == "BREAKOUT_RETEST":
        import re
        pattern = r"Broken (?:resistance|support)\s+([-+]?\d*\.?\d+(?:[eE][-+]?\d+)?)"
        vals = []
        for item in evidence:
            m = re.search(pattern, item, re.I)
            if m:
                try: vals.append(float(m.group(1)))
                except Exception: pass
        broken = vals[-1] if vals else np.nan
        retest_extreme = safe_float(latest.get("low" if is_buy else "high"), entry)
        if np.isfinite(broken):
            structural = min(broken, retest_extreme) if is_buy else max(broken, retest_extreme)
            source = "Breakout level + retest extreme"
        else:
            structural = retest_extreme
            source = "Retest candle extreme"
    elif school == "SMC_SEQUENCE":
        # Liquidity sweep invalidation: beyond the recent sweep-side extreme.
        recent = df.tail(24)
        structural = safe_float(recent["low"].min() if is_buy else recent["high"].max(), np.nan)
        source = "Liquidity-sweep extreme"
    elif school == "PRICE_ACTION_REVERSAL":
        recent = df.tail(4)
        structural = safe_float(recent["low"].min() if is_buy else recent["high"].max(), np.nan)
        source = "Reversal-pattern wick extreme"
    elif school == "TREND_CONTINUATION":
        structural = last_swing("low" if is_buy else "high")
        if not np.isfinite(structural):
            recent = df.tail(12)
            structural = safe_float(recent["low"].min() if is_buy else recent["high"].max(), np.nan)
            source = "12-bar structure fallback"
        else:
            source = "Last confirmed Higher Low" if is_buy else "Last confirmed Lower High"
    else:  # indicator trend or any future school
        structural = last_swing("low" if is_buy else "high")
        if not np.isfinite(structural):
            recent = df.tail(12)
            structural = safe_float(recent["low"].min() if is_buy else recent["high"].max(), np.nan)
        source = "Confirmed swing structure"

    if not np.isfinite(structural):
        return None
    sl = structural - buffer if is_buy else structural + buffer
    # Ensure the stop is outside the structure and not inside normal noise.
    min_risk = max(0.35 * atr, buffer * 1.5)
    if is_buy and entry - sl < min_risk:
        sl = entry - min_risk
    elif (not is_buy) and sl - entry < min_risk:
        sl = entry + min_risk
    risk = abs(entry - sl)
    # Reject implausibly distant structural stops rather than silently replacing them with ATR.
    if not np.isfinite(risk) or risk <= 0 or risk > 3.5 * atr:
        return None

    old = base_levels or {}
    # TP1 is anchored to the requested 300 broker points. TP2/TP3 extend
    # the move only when the risk structure allows it; they are not arbitrary
    # pip labels and are recalculated after the structural stop is finalized.
    target_distance = fixed_target_distance("", BASE_TARGET_POINTS, entry)
    # Pair-specific precision is injected by the caller below when available.
    target_distance = safe_float(old.get("fixed_target_distance"), target_distance)
    t1 = entry + sign * target_distance
    t2 = entry + sign * max(target_distance * 1.50, risk * 1.30)
    t3 = entry + sign * max(target_distance * 2.00, risk * 1.90)
    rr1 = (t1-entry)*sign/risk
    rr2 = (t2-entry)*sign/risk
    rr3 = (t3-entry)*sign/risk
    return {
        "entry": entry, "stop_loss": sl, "target1": t1, "target2": t2, "target3": t3,
        "risk": risk, "risk_reward_1": rr1, "risk_reward_2": rr2, "risk_reward_3": rr3,
        "sources": {"sl": f"{source} + {buffer/atr:.2f} ATR buffer", "tp1": f"Fixed {BASE_TARGET_POINTS} broker points",
                    "tp2": "Extended target: max(1.5 × TP1 distance, 1.3R)",
                    "tp3": "Extended target: max(2 × TP1 distance, 1.9R)"},
        "target_points": BASE_TARGET_POINTS, "target_distance": target_distance,
        "sl_level_price": structural, "sl_method": "SCHOOL_SPECIFIC_STRUCTURAL"
    }


def independent_opportunity_engine(df, current_price, pair_name, symbol=None, mtf_details=None):
    """Independent setup generators. A valid setup from one school is not vetoed by another school.
    Returns candidates with their own direction, entry, structural SL and three targets.
    """
    out = {"candidates": [], "primary": None, "diagnostics": {"schools_checked": [], "rejections": []}}
    mtf_details = mtf_details or {}
    if df is None or len(df) < 60 or not np.isfinite(safe_float(current_price, np.nan)):
        out["diagnostics"]["rejections"].append("بيانات غير كافية: يلزم 60 شمعة على الأقل")
        return out
    xdf = df.copy()
    if not {"atr", "ema20", "ema50", "ema200", "rsi"}.issubset(xdf.columns):
        xdf = build_features(xdf, profile_for(pair_name))
    last = xdf.iloc[-1]
    price = safe_float(current_price, safe_float(last.get("close"), np.nan))
    atr = safe_float(last.get("atr"), np.nan)
    if not np.isfinite(price) or not np.isfinite(atr) or atr <= 0:
        out["diagnostics"]["rejections"].append("ATR/السعر غير صالح")
        return out

    def add_candidate(school, direction, confidence, reason, evidence=None):
        if direction not in ("BUY", "SELL"):
            return
        base_levels = None
        try:
            base_levels = calculate_ict_sl_tp(xdf, direction, price, profile_for(pair_name))
        except Exception:
            base_levels = None
        if base_levels is None:
            base_levels = {}
        base_levels["fixed_target_distance"] = fixed_target_distance(pair_name, BASE_TARGET_POINTS, price)
        # Each school places its stop beyond its own invalidation structure.
        try:
            levels = calculate_school_structural_levels(
                xdf, direction, price, atr, school, evidence=evidence, base_levels=base_levels
            )
        except Exception:
            levels = None
        try:
            valid, why = validate_levels(direction, levels, profile_for(pair_name)) if levels else (False, "لا يوجد مستوى هيكلي صالح لهذه المدرسة")
        except Exception:
            valid, why = False, "تعذر التحقق من المستويات الهيكلية"
        if not valid:
            out["diagnostics"]["rejections"].append(f"{school}: {why}")
            return
        # 1H creates the setup; 15M and 5M provide independent confirmation context.
        # Missing lower-timeframe data is reported, not fabricated or silently treated as aligned.
        def tf_match(tf_name):
            item = mtf_details.get(tf_name, {}) if isinstance(mtf_details, dict) else {}
            if not item.get("available"):
                return "UNAVAILABLE"
            bias = str(item.get("bias", "NEUTRAL")).upper()
            wanted = "BULLISH" if direction == "BUY" else "BEARISH"
            return "ALIGNED" if bias == wanted else "CONFLICT" if bias in ("BULLISH", "BEARISH") else "NEUTRAL"
        m15 = tf_match("M15")
        m5 = tf_match("M5")
        if m15 == "ALIGNED": confidence += 3.0
        elif m15 == "CONFLICT": confidence -= 7.0
        if m5 == "ALIGNED": confidence += 2.0
        elif m5 == "CONFLICT": confidence -= 4.0
        confidence = float(clamp(confidence, 50, 95))
        candidate = {"school":school, "direction":direction, "confidence":round(confidence,1),
                     "reason":reason, "evidence":list(evidence or []), "levels":levels,
                     "entry":price, "stop_loss":levels["stop_loss"],
                     "target1":levels["target1"], "target2":levels["target2"],
                     "target3":levels["target3"], "risk_reward_2":levels.get("risk_reward_2",0),
                     "target_points":BASE_TARGET_POINTS,
                     "target_distance":fixed_target_distance(pair_name, BASE_TARGET_POINTS, price),
                     "confirmation_15m":m15, "entry_timing_5m":m5,
                     "status":"SIGNAL_READY" if m15 != "CONFLICT" and m5 != "CONFLICT" else "CONFIRMATION_CONFLICT"}
        out["candidates"].append(candidate)

    # 1) SMC: its own completed sequence is sufficient; no PA/indicator consensus required.
    out["diagnostics"]["schools_checked"].append("SMC")
    try:
        smc = smc_setup_engine(xdf, lookback=40)
        if smc.get("state") == "ENTRY_CONFIRMED":
            add_candidate("SMC_SEQUENCE", smc.get("direction"), 82,
                          "Sweep → Displacement → FVG → Mitigation → Rejection مكتمل",
                          smc.get("details", []))
        else:
            out["diagnostics"]["rejections"].append("SMC: " + str(smc.get("label", smc.get("state", "غير مكتمل"))))
    except Exception as exc:
        out["diagnostics"]["rejections"].append(f"SMC: {exc}")

    # 2) Price Action reversal: a strong reversal candle at a recent range extreme.
    out["diagnostics"]["schools_checked"].append("PRICE_ACTION_REVERSAL")
    try:
        pa = price_action_engine(xdf)
        direction = pa.get("direction")
        patterns = [str(z) for z in pa.get("patterns", [])]
        recognized = {"BULLISH_ENGULFING","BEARISH_ENGULFING","BULLISH_PIN_BAR",
                      "BEARISH_PIN_BAR","HAMMER","SHOOTING_STAR"}
        if direction in ("BUY","SELL") and pa.get("candle_quality",0) >= 48 and any(z in recognized for z in patterns):
            recent = xdf.tail(24)
            near_edge = ((direction == "BUY" and price <= safe_float(recent["low"].min(),price)+0.65*atr) or
                         (direction == "SELL" and price >= safe_float(recent["high"].max(),price)-0.65*atr))
            if near_edge:
                add_candidate("PRICE_ACTION_REVERSAL", direction, max(65, pa.get("confidence",0)),
                              "نموذج انعكاس سعري مكتمل قرب طرف النطاق", patterns + pa.get("evidence",[]))
            else:
                out["diagnostics"]["rejections"].append("Price Action: نموذج موجود لكن ليس عند طرف نطاق واضح")
        else:
            out["diagnostics"]["rejections"].append("Price Action: لا يوجد نموذج انعكاس مكتمل بالقوة المطلوبة")
    except Exception as exc:
        out["diagnostics"]["rejections"].append(f"Price Action: {exc}")

    # 3) Traditional S/R bounce: wick rejection at recent support/resistance.
    out["diagnostics"]["schools_checked"].append("SUPPORT_RESISTANCE_BOUNCE")
    try:
        tail = xdf.tail(31)
        prior = tail.iloc[:-1]
        support = safe_float(prior["low"].nsmallest(3).median(), np.nan)
        resistance = safe_float(prior["high"].nlargest(3).median(), np.nan)
        op=safe_float(last.get("open"),price); hi=safe_float(last.get("high"),price); lo=safe_float(last.get("low"),price); cl=safe_float(last.get("close"),price)
        lower_wick=min(op,cl)-lo; upper_wick=hi-max(op,cl); body=max(abs(cl-op),1e-12)
        if np.isfinite(support) and abs(lo-support)<=0.30*atr and cl>op and lower_wick>=0.8*body and cl>support:
            add_candidate("TRADITIONAL_SUPPORT_BOUNCE", "BUY", 69, "ارتداد من دعم مع ذيل سفلي وإغلاق صاعد", [f"Support {support:.6g}"])
        if np.isfinite(resistance) and abs(hi-resistance)<=0.30*atr and cl<op and upper_wick>=0.8*body and cl<resistance:
            add_candidate("TRADITIONAL_RESISTANCE_BOUNCE", "SELL", 69, "ارتداد من مقاومة مع ذيل علوي وإغلاق هابط", [f"Resistance {resistance:.6g}"])
    except Exception as exc:
        out["diagnostics"]["rejections"].append(f"S/R: {exc}")

    # 4) Trend continuation: pullback to EMA20/50 followed by a directional close.
    out["diagnostics"]["schools_checked"].append("TREND_CONTINUATION")
    try:
        e20=safe_float(last.get("ema20"),np.nan); e50=safe_float(last.get("ema50"),np.nan); e200=safe_float(last.get("ema200"),np.nan)
        rsi=safe_float(last.get("rsi"),50); macd=safe_float(last.get("macd"),np.nan); macds=safe_float(last.get("macd_signal"),np.nan)
        recent=xdf.tail(6)
        if np.isfinite(e20) and np.isfinite(e50) and np.isfinite(e200):
            bull=(e20>e50>e200 and price>e20 and safe_float(recent["low"].min(),price)<=e20+0.35*atr and
                  safe_float(last.get("close"),price)>safe_float(last.get("open"),price) and 48<=rsi<=74 and
                  (not np.isfinite(macd) or not np.isfinite(macds) or macd>=macds))
            bear=(e20<e50<e200 and price<e20 and safe_float(recent["high"].max(),price)>=e20-0.35*atr and
                  safe_float(last.get("close"),price)<safe_float(last.get("open"),price) and 26<=rsi<=52 and
                  (not np.isfinite(macd) or not np.isfinite(macds) or macd<=macds))
            if bull: add_candidate("TREND_CONTINUATION", "BUY", 72, "اتجاه صاعد + رجوع EMA20 + استئناف صاعد", [f"RSI {rsi:.1f}"])
            if bear: add_candidate("TREND_CONTINUATION", "SELL", 72, "اتجاه هابط + رجوع EMA20 + استئناف هابط", [f"RSI {rsi:.1f}"])
    except Exception as exc:
        out["diagnostics"]["rejections"].append(f"Continuation: {exc}")

    # 5) Breakout + retest: prior close broke a 20-bar boundary, latest bar retested it.
    out["diagnostics"]["schools_checked"].append("BREAKOUT_RETEST")
    try:
        if len(xdf)>=25:
            prev=xdf.iloc[-2]; base=xdf.iloc[-22:-2]
            rh=safe_float(base["high"].max(),np.nan); rl=safe_float(base["low"].min(),np.nan)
            prev_close=safe_float(prev.get("close"),np.nan)
            bullish=(np.isfinite(rh) and prev_close>rh and lo<=rh+0.20*atr and price>rh and safe_float(last.get("close"),price)>safe_float(last.get("open"),price))
            bearish=(np.isfinite(rl) and prev_close<rl and hi>=rl-0.20*atr and price<rl and safe_float(last.get("close"),price)<safe_float(last.get("open"),price))
            if bullish: add_candidate("BREAKOUT_RETEST", "BUY", 76, "كسر قمة 20 شمعة ثم إعادة اختبار ناجحة", [f"Broken resistance {rh:.6g}"])
            if bearish: add_candidate("BREAKOUT_RETEST", "SELL", 76, "كسر قاع 20 شمعة ثم إعادة اختبار ناجحة", [f"Broken support {rl:.6g}"])
    except Exception as exc:
        out["diagnostics"]["rejections"].append(f"Breakout: {exc}")

    # 6) Classical indicator trend is a standalone lower-priority path, not a veto.
    out["diagnostics"]["schools_checked"].append("TECHNICAL_INDICATORS")
    try:
        e20=safe_float(last.get("ema20"),np.nan); e50=safe_float(last.get("ema50"),np.nan); e200=safe_float(last.get("ema200"),np.nan)
        rsi=safe_float(last.get("rsi"),50); adx=safe_float(last.get("adx"),0)
        macd=safe_float(last.get("macd"),np.nan); macds=safe_float(last.get("macd_signal"),np.nan)
        if np.isfinite(e20+e50+e200) and adx>=20:
            if price>e20>e50>e200 and rsi>=55 and (not np.isfinite(macd) or not np.isfinite(macds) or macd>macds):
                add_candidate("TECHNICAL_INDICATORS", "BUY", 64, "توافق EMA + RSI + MACD + ADX", [f"RSI {rsi:.1f}",f"ADX {adx:.1f}"])
            elif price<e20<e50<e200 and rsi<=45 and (not np.isfinite(macd) or not np.isfinite(macds) or macd<macds):
                add_candidate("TECHNICAL_INDICATORS", "SELL", 64, "توافق EMA + RSI + MACD + ADX", [f"RSI {rsi:.1f}",f"ADX {adx:.1f}"])
    except Exception as exc:
        out["diagnostics"]["rejections"].append(f"Indicators: {exc}")

    # Deduplicate same school/direction and prioritize strongest complete setup.
    out["candidates"].sort(key=lambda c: (c.get("status") == "SIGNAL_READY", c["confidence"], c["risk_reward_2"]), reverse=True)
    ready_candidates = [c for c in out["candidates"] if c.get("status") == "SIGNAL_READY"]
    if ready_candidates:
        out["primary"] = ready_candidates[0]
    return out



def _bias_from_slice(df_s, pair_name):
    if df_s is None or len(df_s) < 60: return "NEUTRAL", 50.0
    try:
        x = df_s.copy()
        x["ema20"] = x["close"].ewm(span=20, adjust=False).mean()
        x["ema50"] = x["close"].ewm(span=50, adjust=False).mean()
        x["ema200"] = x["close"].ewm(span=200, adjust=False).mean()
        l = x.iloc[-1]; bu = be = 0
        if l["ema20"] > l["ema50"]: bu += 1
        elif l["ema20"] < l["ema50"]: be += 1
        if l["ema50"] > l["ema200"]: bu += 1
        elif l["ema50"] < l["ema200"]: be += 1
        if bu > be: return "BULLISH", 60.0 + bu*5
        if be > bu: return "BEARISH", 60.0 + be*5
        return "NEUTRAL", 50.0
    except Exception: return "NEUTRAL", 50.0




def _weekly_bias_from_slice(df_s, pair_name):
    if df_s is None or len(df_s) < 100: return "NEUTRAL"
    try:
        w = df_s.resample("1W").agg({"open":"first","high":"max","low":"min",
                                      "close":"last","volume":"sum"}).dropna()
        if len(w) < 10: return "NEUTRAL"
        sma = w["close"].rolling(min(20, len(w))).mean().iloc[-1]
        last = w["close"].iloc[-1]
        if not np.isfinite(sma): return "NEUTRAL"
        if last > sma * 1.005: return "BULLISH"
        if last < sma * 0.995: return "BEARISH"
        return "NEUTRAL"
    except Exception: return "NEUTRAL"





@st.cache_data(ttl=600, show_spinner=False)
def backtest_smc_sequence(symbol, pair_name, period="1y", interval="4h",
                          lookback=40, max_holding_bars=20):
    """Conservative SMC sequence backtest; signal uses data up to bar i, entry at i+1 open."""
    try:
        raw = get_historical_data(symbol, period, interval)
        if raw is None or len(raw) < 120:
            return {"error": "بيانات تاريخية غير كافية للاختبار (يلزم 120 شمعة على الأقل)."}
        df = raw.copy().reset_index(drop=False)
        # Normalize OHLC column names while preserving calculated indicator columns.
        cols = {str(c).lower(): c for c in df.columns}
        for required in ("open", "high", "low", "close"):
            if required not in cols:
                return {"error": f"عمود {required.upper()} غير موجود في البيانات."}
        df = df.rename(columns={cols[k]: k for k in ("open", "high", "low", "close")})
        # ATR is often absent in raw historical downloads (Yahoo data is OHLCV only).
        # Rebuild it from normalized OHLC instead of aborting the backtest.
        atr_period = safe_int(profile_for(pair_name).get("atr_period", 14), 14)
        atr_period = max(2, min(atr_period, 100))
        try:
            computed_atr = calc_atr(df, atr_period)
            if "atr" in cols:
                existing_atr = pd.to_numeric(df[cols["atr"]], errors="coerce")
                # Preserve valid precomputed values; repair missing/invalid values with OHLC ATR.
                df["atr"] = existing_atr.where(existing_atr.gt(0) & np.isfinite(existing_atr), computed_atr)
            else:
                df["atr"] = computed_atr
            df["atr"] = pd.to_numeric(df["atr"], errors="coerce")
        except Exception as atr_exc:
            return {"error": f"تعذر حساب ATR من بيانات OHLC: {atr_exc}"}
        if df["atr"].dropna().empty or not np.isfinite(df["atr"].dropna().iloc[-1]) or df["atr"].dropna().iloc[-1] <= 0:
            return {"error": "بيانات OHLC لا تكفي لحساب ATR صالح؛ يلزم بيانات High/Low/Close سليمة وعدد شموع كافٍ."}

        trades, skipped = [], 0
        i = max(60, lookback)
        while i < len(df) - max_holding_bars - 2:
            hist = df.iloc[:i+1].copy()
            setup = smc_setup_engine(hist, lookback=lookback)
            if setup.get("state") != "ENTRY_CONFIRMED":
                i += 1
                continue

            direction = setup.get("direction")
            zone_lo, zone_hi = setup.get("zone_low"), setup.get("zone_high")
            atr = safe_float(hist.iloc[-1].get("atr"), 0)
            if direction not in ("BUY", "SELL") or not np.isfinite(atr) or atr <= 0 or zone_lo is None or zone_hi is None:
                skipped += 1
                i += 1
                continue

            entry_i = i + 1
            entry = safe_float(df.iloc[entry_i].get("open"), np.nan)
            if not np.isfinite(entry):
                skipped += 1
                i += 1
                continue
            buffer = 0.20 * atr
            sl = (float(zone_lo) - buffer) if direction == "BUY" else (float(zone_hi) + buffer)
            risk = abs(entry - sl)
            if risk <= 0:
                skipped += 1
                i += 1
                continue

            candidate_target = safe_float(setup.get("target"), np.nan)
            if direction == "BUY":
                target = candidate_target if np.isfinite(candidate_target) and candidate_target > entry else entry + 2.0*risk
                rr = (target-entry)/risk
            else:
                target = candidate_target if np.isfinite(candidate_target) and candidate_target < entry else entry - 2.0*risk
                rr = (entry-target)/risk
            if rr < 1.0:
                target = entry + 2.0*risk if direction == "BUY" else entry - 2.0*risk
                rr = 2.0

            outcome, exit_price, exit_i = "OPEN", None, None
            end_i = min(len(df)-1, entry_i+max_holding_bars)
            for j in range(entry_i, end_i+1):
                bar = df.iloc[j]
                hi, lo = safe_float(bar.get("high"), np.nan), safe_float(bar.get("low"), np.nan)
                if not np.isfinite(hi) or not np.isfinite(lo):
                    continue
                # Conservative ordering: if stop and target are both touched in one bar, count stop first.
                if direction == "BUY":
                    if lo <= sl:
                        outcome, exit_price, exit_i = "LOSS", sl, j
                        break
                    if hi >= target:
                        outcome, exit_price, exit_i = "WIN", target, j
                        break
                else:
                    if hi >= sl:
                        outcome, exit_price, exit_i = "LOSS", sl, j
                        break
                    if lo <= target:
                        outcome, exit_price, exit_i = "WIN", target, j
                        break
            if outcome == "OPEN":
                exit_price = safe_float(df.iloc[end_i].get("close"), entry)
                exit_i = end_i
                outcome = "TIME_EXIT"
                r_value = ((exit_price-entry)/risk) if direction == "BUY" else ((entry-exit_price)/risk)
            else:
                r_value = rr if outcome == "WIN" else -1.0

            trades.append({
                "signal_time": str(df.iloc[i].get("Date", df.index[i])),
                "entry_time": str(df.iloc[entry_i].get("Date", df.index[entry_i])),
                "direction": direction, "entry": entry, "stop": sl, "target": target,
                "outcome": outcome, "R": float(r_value), "bars_held": int(exit_i-entry_i),
                "setup_state": setup.get("state")
            })
            # Avoid overlapping trades: resume after the simulated position closes.
            i = max(i+1, exit_i+1)

        if not trades:
            return {"trades": 0, "wins": 0, "losses": 0, "timeouts": 0,
                    "win_rate": 0.0, "total_R": 0.0, "expectancy_R": 0.0,
                    "profit_factor": 0.0, "max_drawdown_R": 0.0,
                    "trades_log": [], "skipped": skipped,
                    "note": "لم تُكتشف نماذج مكتملة وفق شروط المحرك خلال الفترة المختارة."}

        vals = [t["R"] for t in trades]
        wins = sum(t["outcome"] == "WIN" for t in trades)
        losses = sum(t["outcome"] == "LOSS" for t in trades)
        timeouts = sum(t["outcome"] == "TIME_EXIT" for t in trades)
        gross_win = sum(x for x in vals if x > 0)
        gross_loss = abs(sum(x for x in vals if x < 0))
        equity, peak, max_dd = 0.0, 0.0, 0.0
        for r in vals:
            equity += r
            peak = max(peak, equity)
            max_dd = max(max_dd, peak-equity)
        return {
            "trades": len(trades), "wins": wins, "losses": losses, "timeouts": timeouts,
            "win_rate": wins/len(trades)*100, "total_R": sum(vals),
            "expectancy_R": sum(vals)/len(vals),
            "profit_factor": gross_win/max(gross_loss, 1e-9),
            "max_drawdown_R": max_dd, "trades_log": trades[-100:],
            "skipped": skipped,
            "note": "اختبار محافظ: الدخول عند افتتاح الشمعة التالية، والوقف يُحسب أولًا عند لمس الوقف والهدف داخل الشمعة نفسها. لا يشمل السبريد/العمولة/الانزلاق."
        }
    except Exception as exc:
        return {"error": f"تعذر إجراء اختبار SMC: {exc}"}


@st.cache_data(ttl=600, show_spinner=False)
def quick_backtest(symbol, pair_name, lookback=200, run_mc=True):
    try:
        dff = get_historical_data(symbol, "1y", "1h")
        if dff is None or len(dff) < lookback + 50: return None
        prof = profile_for(pair_name)
        try:
            dxy_df = get_historical_data("DX-Y.NYB", "1y", "4h")
            dxy_b = _bias_from_slice(dxy_df, "DXY")[0] if dxy_df is not None else "NEUTRAL"
        except Exception: dxy_b = "NEUTRAL"
        try: gc = get_gold_dxy_correlation() if ("Gold" in pair_name or "XAU" in pair_name.upper()) else None
        except Exception: gc = None
        try:
            ccs = get_currency_strength_matrix()
            st.session_state["_ccy_strength_cache"] = ccs
            rd, _ = get_interest_rate_differential(pair_name)
            rk = get_risk_sentiment(); bd = get_bond_yields()
        except Exception: ccs, rd, rk, bd = None, 0.0, None, None
        df = dff.copy()
        w = 0; l = 0; tr = 0.0; eq = 0.0; pk = 0.0; mdd = 0.0
        tlog = []; mlt = []
        si = 100; ei = len(df) - 20
        for i in range(si, ei):
            sl_df = df.iloc[:i].copy()
            price = float(df["close"].iloc[i-1])
            mb, mcf = _bias_from_slice(sl_df, pair_name)
            wb = _weekly_bias_from_slice(sl_df, pair_name)
            pcd = {"mtf_bias": mb, "mtf_conf": mcf, "mtf_details": {},
                   "weekly_bias": wb, "dxy_bias": dxy_b, "gold_corr": gc,
                   "ccy_strength": ccs, "rate_diff": rd, "risk": rk,
                   "bonds": bd, "sentiment": None}
            try:
                res = generate_signal(sl_df, price, pair_name, symbol,
                                      skip_external_filters=True, precomputed=pcd)
            except Exception: continue
            if res["signal"] == "WAIT" or res["levels"] is None: continue
            if res["execution_status"] != "EXECUTE": continue
            slv = res["levels"]["stop_loss"]; t1 = res["levels"]["target1"]
            d = res["signal"]; rr1 = res["levels"]["risk_reward_1"]
            fut = df.iloc[i:i+20]
            htp = hsl = False; out = "OPEN"
            for _, row in fut.iterrows():
                if d == "BUY":
                    if row["low"] <= slv: hsl = True; out = "LOSS"; break
                    if row["high"] >= t1: htp = True; out = "WIN"; break
                else:
                    if row["high"] >= slv: hsl = True; out = "LOSS"; break
                    if row["low"] <= t1: htp = True; out = "WIN"; break
            if htp: w += 1; tr += rr1; eq += rr1
            elif hsl: l += 1; tr -= 1.0; eq -= 1.0
            else: continue
            try:
                feat = extract_ml_features(res, d)
                mlt.append({"features": feat, "label": 1 if htp else 0})
            except Exception: pass
            pk = max(pk, eq); mdd = max(mdd, pk - eq)
            tlog.append({"bar_index": i, "direction": d, "outcome": out,
                         "r": rr1 if htp else -1.0,
                         "grade": res.get("trade_grade","?"),
                         "confidence": res["confidence"]})
        tot = w + l
        if tot == 0:
            return {"trades":0,"wins":0,"losses":0,"win_rate":0,"total_R":0,
                    "expectancy":0,"profit_factor":0,"max_drawdown":0,"sharpe":0,
                    "avg_r":0,"trades_log":[],"monte_carlo":None,"ml_trades":[]}
        ar = tr/tot
        wr_ = [t["r"] for t in tlog if t["outcome"] == "WIN"]
        lr_ = [t["r"] for t in tlog if t["outcome"] == "LOSS"]
        alr = wr_ + lr_
        sh = 0.0
        if len(alr) > 1:
            rs = float(np.std(alr, ddof=1))
            sh = (ar/rs*np.sqrt(len(alr))) if rs > 0 else 0.0
        mcr = monte_carlo_simulation(alr, 1000) if run_mc and len(alr) >= 5 else None
        return {"trades": tot, "wins": w, "losses": l,
                "win_rate": w/tot*100, "total_R": tr, "expectancy": ar, "avg_r": ar,
                "profit_factor": sum(wr_)/max(abs(sum(lr_)), 1e-9),
                "max_drawdown": mdd, "sharpe": sh,
                "trades_log": tlog[-50:], "monte_carlo": mcr, "ml_trades": mlt}
    except Exception as e:
        return {"error": str(e)}








@st.cache_data(ttl=600, show_spinner=False)
def get_all_signals_parallel():
    results = []
    def one(pn, sym):
        try:
            p, _ = get_spot_price(sym)
            d = get_historical_data(sym, "6mo", "1h")
            if p is None or d is None: return None
            r = generate_signal(d, p, pn, sym, skip_external_filters=False)
            independent = independent_opportunity_engine(r.get("df", d), p, pn, sym, r.get("mtf_details"))
            primary = independent.get("primary")
            if primary:
                # Independent setup path wins for discovery; consensus engine remains visible as context.
                sig_ = primary["direction"]
                lv = primary["levels"] or {}
                r["signal"] = sig_
                r["confidence"] = max(safe_float(r.get("confidence"),0), primary["confidence"])
                r["levels"] = lv
                r["execution_status"] = "SIGNAL_READY"
                r["execution_reason"] = f"{primary['school']}: {primary['reason']}"
                r["trade_grade"] = "A" if primary["confidence"] >= 75 else ("B" if primary["confidence"] >= 68 else "C")
                r["independent_opportunity"] = primary
            else:
                lv = r["levels"] or {}
                sig_ = r["signal"]
            r["opportunity_candidates"] = independent.get("candidates", [])
            r["opportunity_diagnostics"] = independent.get("diagnostics", {})




            ec_score = 0; ec_verdict = "—"
            if sig_ in ("BUY","SELL") and lv:
                try:
                    ec = entry_confirmation_score(r.get("df"), sig_, lv, pn)
                    if ec:
                        ec_score = ec["score"]
                        ec_verdict = ec["verdict_text"]
                except Exception: pass




            orig_gate_ok = False; orig_gate = "—"; orig_gate_msg = "—"
            if sig_ in ("BUY","SELL"):
                orig_gate_ok, orig_gate_msg = passes_confidence_gate(r["confidence"], ec_score)
                if r.get("execution_status") != "EXECUTE":
                    orig_gate_ok = False
                    orig_gate_msg = r.get("execution_reason", "Execution filters did not pass")
                if safe_float(r.get("analysis_completeness"), 0) < MIN_ANALYSIS_COMPLETENESS:
                    orig_gate_ok = False
                    orig_gate_msg = f"Analysis coverage below {MIN_ANALYSIS_COMPLETENESS:.0f}%"
                orig_gate = "✅" if orig_gate_ok else "❌"




            flip_sig = "—"; flip_conf_raw = 0; flip_status = "NONE"; flip_icon = ""
            flip_sl = "—"; flip_tp1 = "—"; flip_tp2 = "—"; flip_tp3 = "—"
            flip_rr1 = "—"; flip_sl_src = "—"
            flip_ec_score = 0; flip_ec_verdict = "—"; flip_grade_col = "—"
            flip_confidence_pct = 0
            flip_gate = "—"




            if sig_ in ("BUY", "SELL"):
                try:
                    fl = detect_signal_flip(r.get("df"), p, sig_, profile_for(pn))
                    if fl and fl.get("flip_signal"):
                        flip_sig = fl["flip_signal"]
                        flip_conf_raw = round(fl["confidence"], 0)
                        flip_status = fl["status"]
                        if fl["status"] == "STRONG_FLIP": flip_icon = "🚨"
                        elif fl["status"] == "POSSIBLE_FLIP": flip_icon = "⚠️"
                        else: flip_icon = "💡"
                        flip_confidence_pct = flip_raw_to_pct(fl["confidence"])
                        nl = fl.get("new_levels")
                        if nl:
                            flip_sl = fmt_price(nl["stop_loss"], pn)
                            flip_tp1 = fmt_price(nl["target1"], pn)
                            flip_tp2 = fmt_price(nl["target2"], pn)
                            flip_tp3 = fmt_price(nl["target3"], pn)
                            flip_rr1 = f"1:{nl['risk_reward_1']:.2f}"
                            flip_sl_src = nl.get("sources", {}).get("sl", "—")
                            fc = entry_confirmation_score(
                                r.get("df"), flip_sig, nl, pn)
                            if fc:
                                flip_ec_score = fc["score"]
                                flip_ec_verdict = fc["verdict_text"]
                                flip_grade_col = compute_flip_grade(
                                    flip_confidence_pct, fc["score"])
                        flip_gate_ok, _ = passes_confidence_gate(
                            flip_confidence_pct, flip_ec_score)
                        if r.get("execution_status") != "EXECUTE" or safe_float(r.get("analysis_completeness"),0) < MIN_ANALYSIS_COMPLETENESS:
                            flip_gate_ok = False
                        flip_gate = "✅" if flip_gate_ok else "❌"
                except Exception: pass




            return {
                "الزوج": pn, "الإشارة": sig_,
                "الثقة": round(r["confidence"], 1),
                "🎯 تأكيد": f"{ec_verdict} ({ec_score})" if ec_verdict != "—" else "—",
                "🚦 أصلي": orig_gate, "Gate Reason": orig_gate_msg,
                "Grade": r.get("trade_grade", "WAIT"),
                "🔄 Flip": f"{flip_icon} {flip_sig}" if flip_sig != "—" else "—",
                "Flip Raw": flip_conf_raw if flip_conf_raw > 0 else "—",
                "Flip Conf%": flip_confidence_pct if flip_confidence_pct > 0 else "—",
                "Flip Status": flip_status if flip_status != "NONE" else "—",
                "🎯 Flip تأكيد": f"{flip_ec_verdict} ({flip_ec_score})" if flip_ec_score > 0 else "—",
                "🚦 Flip": flip_gate,
                "Flip Grade": flip_grade_col,
                "🛑 F-SL": flip_sl,
                "🎯 F-TP1": flip_tp1, "🎯 F-TP2": flip_tp2, "🎯 F-TP3": flip_tp3,
                "F-RR1": flip_rr1, "F-SL Src": flip_sl_src,
                "BUY": round(r["buy_score"], 1), "SELL": round(r["sell_score"], 1),
                "MTF": r["mtf_bias"], "MTF Confidence": round(r.get("mtf_conf",0),1),
                "Weekly": r["weekly_bias"],
                "Regime": r["regime"],
                "Conf": round(r["weighted_confluence"], 0),
                "Confirm": round(r["confirmation_score"], 1),
                "Analysis Coverage": r.get("analysis_completeness", 0),
                "SMC Quality": r.get("smc_quality_score", 0),
                "Temporal": r.get("temporal_score", 0),
                "MTF Available": f"{r.get('mtf_available_count',0)}/{r.get('mtf_total_count',0)}",
                "Execution": r["execution_status"],
                "Setup School": (primary.get("school") if primary else "—"),
                "Setup Reason": (primary.get("reason") if primary else r.get("execution_reason", "—")),
                "Candidate Count": len(independent.get("candidates", [])),
                "Candidate Schools": ", ".join(dict.fromkeys(c.get("school", "") for c in independent.get("candidates", []))),
                "السعر": fmt_price(p, pn),
                "SL": fmt_price(lv.get("stop_loss"), pn),
                "SLsrc": lv.get("sources", {}).get("sl", "—"),
                "TP1": fmt_price(lv.get("target1"), pn),
                "RR3": round(lv.get("risk_reward_3", 0), 2) if lv else 0,
                "_ec_score": ec_score, "_flip_ec_score": flip_ec_score}
        except Exception: return None
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex:
        futs = {ex.submit(one, p, s): (p, i) for i, (p, s) in enumerate(PAIRS.items())}
        for f in concurrent.futures.as_completed(futs):
            try:
                r = f.result()
                if r: results.append(r)
            except Exception: pass
    if not results: return pd.DataFrame()
    out = pd.DataFrame(results)
    def sort_key(row):
        gate_score = 0
        if row.get("🚦 أصلي") == "✅": gate_score += 100
        if row.get("🚦 Flip") == "✅": gate_score += 100
        max_score = max(row.get("_ec_score", 0), row.get("_flip_ec_score", 0))
        coverage = safe_float(row.get("Analysis Coverage"), 0)
        smc = safe_float(row.get("SMC Quality"), 0)
        temporal = safe_float(row.get("Temporal"), 0)
        confluence = safe_float(row.get("Conf"), 0)
        mtf_available = str(row.get("MTF Available", "0/0")).split("/")
        mtf_ratio = (safe_float(mtf_available[0], 0) / max(safe_float(mtf_available[-1], 0), 1))
        composite = 0.35*max_score + 0.20*safe_float(row.get("الثقة"),0) + \
                    0.15*confluence + 0.10*smc + 0.10*temporal + 0.10*coverage
        sig = row["الإشارة"]
        sp_ = {"BUY": 0, "SELL": 1, "WAIT": 2}.get(sig, 3)
        return (-gate_score, -coverage, -composite, -mtf_ratio, sp_)
    out["_sort"] = out.apply(sort_key, axis=1)
    out = out.sort_values("_sort").drop(columns=["_sort"])
    return out








def find_strongest_trades(max_trades=MAX_STRONG_TRADES):
    """
    يعيد أفضل N إشارات (BUY/SELL مع مستويات SL/TP) مرتبة حسب القوة.
    لا يشترط اجتياز البوابة — بل يعرض حالة البوابة لكل صفقة بوضوح.
    """
    df = get_all_signals_parallel()
    if df is None or df.empty:
        return {"status": "NONE",
                "message": "تعذر جلب البيانات — جرب 🔄 تحديث"}




    valid = df[df["الإشارة"].isin(["BUY", "SELL"])].copy()
    if valid.empty:
        return {"status": "NONE",
                "message": "لا يوجد اتجاه مرشح واضح حاليًا. راجع تغطية البيانات والفريمات ثم أعد التحديث."}




    def calc_score(row):
        ec_o = safe_float(row.get("_ec_score"), 0)
        conf_o = safe_float(row.get("الثقة"), 0)
        confluence = safe_float(row.get("Conf"), 0)
        smc = safe_float(row.get("SMC Quality"), 0)
        temporal = safe_float(row.get("Temporal"), 0)
        coverage = safe_float(row.get("Analysis Coverage"), 0)
        mtf_available = str(row.get("MTF Available", "0/0")).split("/")
        mtf_ratio = safe_float(mtf_available[0], 0) / max(safe_float(mtf_available[-1], 0), 1)
        mtf_conf = safe_float(row.get("MTF Confidence"), 50) * mtf_ratio
        s_o = (0.20*ec_o + 0.20*conf_o + 0.15*confluence + 0.15*mtf_conf +
               0.10*smc + 0.10*temporal + 0.10*coverage)
        fc = safe_float(row.get("Flip Conf%"), 0)
        ec_f = safe_float(row.get("_flip_ec_score"), 0)
        s_f = (0.20*ec_f + 0.20*fc + 0.15*confluence + 0.15*mtf_conf +
               0.10*smc + 0.10*temporal + 0.10*coverage)
        return max(s_o, s_f)




    valid["_final_score"] = valid.apply(calc_score, axis=1)




    def sort_priority(row):
        passing = (row.get("🚦 أصلي") == "✅") or (row.get("🚦 Flip") == "✅")
        coverage = safe_float(row.get("Analysis Coverage"), 0)
        return (1000.0 if passing else 0.0) + coverage*0.5 + float(row.get("_final_score", 0))




    valid["_sort"] = valid.apply(sort_priority, axis=1)
    valid = valid.sort_values("_sort", ascending=False)




    trades = []
    for _, best in valid.iterrows():
        if len(trades) >= max_trades:
            break
        pair = best["الزوج"]
        sym = PAIRS.get(pair)
        if not sym:
            continue
        price, _ = get_spot_price(sym)
        data = get_historical_data(sym, "6mo", "1h")
        if price is None or data is None:
            continue
        try:
            result = generate_signal(data, price, pair, sym,
                                     skip_external_filters=False)
            independent = independent_opportunity_engine(result.get("df", data), price, pair, sym, result.get("mtf_details"))
            primary = independent.get("primary")
            if primary:
                result["signal"] = primary["direction"]
                result["candidate_direction"] = primary["direction"]
                result["confidence"] = max(safe_float(result.get("confidence"),0), primary["confidence"])
                result["levels"] = primary["levels"]
                result["execution_status"] = "SIGNAL_READY"
                result["execution_reason"] = f"{primary['school']}: {primary['reason']}"
                result["trade_grade"] = ("A+" if primary["confidence"] >= 82 else
                                          "A" if primary["confidence"] >= 75 else
                                          "B" if primary["confidence"] >= 68 else "C")
                result["independent_opportunity"] = primary
                result["opportunity_candidates"] = independent.get("candidates", [])
            elif result["signal"] not in ("BUY", "SELL"):
                continue
        except Exception:
            continue
        if result["signal"] not in ("BUY", "SELL") or result["levels"] is None:
            continue




        ec = None
        try:
            ec = entry_confirmation_score(
                result.get("df"), result["signal"], result["levels"], pair)
        except Exception:
            ec = None




        ec_s = ec["score"] if ec else 0
        gate_ok, gate_msg = passes_confidence_gate(
            result["confidence"], ec_s)
        if result.get("execution_status") not in ("EXECUTE", "SIGNAL_READY"):
            gate_ok = False
            gate_msg = result.get("execution_reason", "Execution filters did not pass")
        elif result.get("execution_status") == "SIGNAL_READY":
            gate_ok = False
            gate_msg = "إشارة مستقلة مكتملة من مدرسة واحدة؛ لم تُلغها المدارس الأخرى. راجع السبريد والأخبار والتوقيت قبل التنفيذ"
        if safe_float(result.get("analysis_completeness"),0) < MIN_ANALYSIS_COMPLETENESS:
            gate_ok = False
            gate_msg = f"اكتمال التحليل أقل من {MIN_ANALYSIS_COMPLETENESS:.0f}%"
        _fresh_mtf_ratio = (result.get("mtf_available_count",0) /
                            max(result.get("mtf_total_count",0),1))
        _fresh_score = (
            0.20*safe_float(ec_s,0) +
            0.20*safe_float(result.get("confidence"),0) +
            0.15*safe_float(result.get("weighted_confluence"),0) +
            0.15*safe_float(result.get("mtf_conf"),0)*_fresh_mtf_ratio +
            0.10*safe_float(result.get("smc_quality_score"),0) +
            0.10*safe_float(result.get("temporal_score"),0) +
            0.10*safe_float(result.get("analysis_completeness"),0))


        trades.append({
            "pair": pair, "price": price, "sym": sym,
            "result": result, "row": best.to_dict(),
            "ec": ec,
            "gate_ok": gate_ok, "gate_msg": gate_msg,
            "independent_ready": result.get("execution_status") == "SIGNAL_READY",
            "analysis_completeness": result.get("analysis_completeness", 0),
            "smc_quality": result.get("smc_quality_score", 0),
            "temporal_score": result.get("temporal_score", 0),
            "mtf_conf": result.get("mtf_conf", 0),
            "score": float(_fresh_score)})




    if not trades:
        return {"status": "NONE",
                "message": "الإشارات المكتشفة لم تنجح إعادة التحليل — جرب 🔄 تحديث"}




    trades.sort(key=lambda t: (not t["gate_ok"], -t["score"]))
    n_pass = sum(1 for t in trades if t["gate_ok"])




    return {"status": "FOUND", "trades": trades,
            "count": len(trades), "n_pass": n_pass}








@st.cache_data(ttl=300, show_spinner=False)
def get_fmp_economic_calendar():
    api_key = get_secret("FMP_API_KEY")
    if not api_key: return []
    try:
        r = requests.get("https://financialmodelingprep.com/api/v3/economic_calendar",
            params={"from": datetime.now().strftime("%Y-%m-%d"),
                    "to": (datetime.now()+timedelta(days=7)).strftime("%Y-%m-%d"),
                    "apikey": api_key}, timeout=10)
        d = r.json()
        return d if isinstance(d, list) else []
    except Exception: return []




def event_risk_message(events, pair_name):
    if not events: return "لا توجد بيانات تقويم"
    b, m = news_time_block(events, pair_name)
    if b: return f"⚠️ {m}"
    return "لا يوجد قفل خبر مطابق"








# ============================================================
# RENDER HELPERS
# ============================================================




def render_signal_card(title, direction, confidence, grade, verdict_text,
                       verdict_color, subtitle="", accent_color=None):
    if accent_color is None:
        accent_color = ("#7cd4a0" if direction == "BUY"
                        else "#f57a7a" if direction == "SELL" else "#f5c87a")
    st.markdown(f"""
    <div style="background:linear-gradient(145deg, #10141c, #0d1017);
                padding:26px 22px; border-radius:22px; text-align:center;
                border:2px solid {accent_color};
                box-shadow:0 0 28px {accent_color}44, 0 16px 40px rgba(0,0,0,0.6);">
        <div style="color:#7d879c; font-size:0.82rem; font-weight:500;
                    letter-spacing:1px;">{title}</div>
        <div style="font-size:3rem; font-weight:800; color:{accent_color};
                    letter-spacing:3px; margin:10px 0; line-height:1;">
            {direction}
        </div>
        <div style="color:#c8d2e2; font-size:1.05rem;">
            Confidence: <b>{confidence:.1f}%</b>
        </div>
        <div style="font-size:1.1rem; font-weight:800;
                    color:{accent_color}; letter-spacing:1.5px; margin-top:8px;">
            Grade: {grade}
        </div>
        <div style="background:{verdict_color}22; padding:8px 16px;
                    border-radius:10px; margin-top:12px;
                    border:1px solid {verdict_color}66;
                    display:inline-block;">
            <span style="color:{verdict_color}; font-weight:700; font-size:0.9rem;">
                {verdict_text}
            </span>
        </div>
        <div style="color:#6b7488; font-size:0.72rem; margin-top:10px;">
            {subtitle}
        </div>
    </div>
    """, unsafe_allow_html=True)








def render_entry_checks(ec, prefix=""):
    if not ec: return
    score = ec["score"]; color = ec["verdict_color"]; text = ec["verdict_text"]
    st.markdown(f"""
    <div style="background:rgba(255,255,255,0.03); padding:8px 16px;
                border-radius:10px; margin-bottom:12px;
                border-left:3px solid {color};">
        <span style="color:#7d879c; font-size:0.82rem;">
            {prefix}Score: <b style="color:{color};">{score}/100</b>
            &nbsp;·&nbsp; <b style="color:{color};">{text}</b>
        </span>
    </div>
    """, unsafe_allow_html=True)
    st.markdown(f"""
    <div style="background:rgba(255,255,255,0.05); border-radius:10px;
                height:10px; overflow:hidden; margin-bottom:14px;">
        <div style="width:{score}%; height:100%;
                    background:linear-gradient(90deg, {color}88, {color});
                    border-radius:10px;"></div>
    </div>
    """, unsafe_allow_html=True)
    cols = st.columns(5)
    for i, ch in enumerate(ec["checks"]):
        with cols[i % 5]:
            pc = "#7cd4a0" if ch["pass"] else "#f57a7a"
            pi = "✅" if ch["pass"] else "❌"
            st.markdown(f"""
            <div style="background:linear-gradient(145deg, #10141c, #0d1017);
                        padding:9px 10px; border-radius:10px;
                        border:1px solid {pc}44; text-align:center;
                        margin-bottom:8px;">
                <div style="font-size:1.1rem;">{ch['icon']}</div>
                <div style="color:#e8edf5; font-size:0.68rem; font-weight:600;
                            margin-top:4px; line-height:1.15;">{ch['name']}</div>
                <div style="color:{pc}; font-size:0.75rem; font-weight:700;
                            margin-top:3px;">{pi} {ch['score']}</div>
            </div>
            """, unsafe_allow_html=True)








def render_trade_plan(levels, pair_name, title="Trade Plan", accent="#e6c87c",
                      dimmed=False):
    if not levels: return
    src = levels.get("sources", {})
    if dimmed:
        st.warning("🔒 **البوابة فشلت — الـ Trade Plan ده للمرجعية فقط.** "
                   "لا تُتداول به حتى يعبر البوابة.")
    st.markdown(f'<div class="section-title" style="color:{accent};">{title} '
                f'<span>Static SL · RR validated</span></div>',
                unsafe_allow_html=True)
    l1, l2, l3, l4, l5 = st.columns(5)
    l1.metric("Entry", fmt_price(levels["entry"], pair_name))
    l2.metric("Stop Loss", fmt_price(levels["stop_loss"], pair_name),
              help=src.get("sl",""))
    l3.metric("TP1", fmt_price(levels["target1"], pair_name),
              help=src.get("tp1",""))
    l4.metric("TP2", fmt_price(levels["target2"], pair_name),
              help=src.get("tp2",""))
    l5.metric("TP3", fmt_price(levels["target3"], pair_name),
              help=src.get("tp3",""))
    rr1, rr2, rr3, _ = st.columns([1,1,1,2])
    rr1.metric("RR·TP1", f"1:{levels['risk_reward_1']:.2f}")
    rr2.metric("RR·TP2", f"1:{levels['risk_reward_2']:.2f}")
    rr3.metric("RR·TP3", f"1:{levels['risk_reward_3']:.2f}")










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
      <div style='font-size:.72rem;color:#8490a2;letter-spacing:2px'>UNIFIED INTELLIGENCE</div>
      <div style='margin-top:10px;padding:5px 10px;border:1px solid #57421f;border-radius:20px;color:#d8b35c;font-size:.68rem'>PREMIUM TERMINAL · V2012</div>
    </div>""", unsafe_allow_html=True)
    st.markdown("---")
    st.markdown("**التنقل السريع**")
    st.markdown("""[⌂ الرئيسية](#bp-home)  
[◈ تحليل السوق](#bp-market)  
[⚙ مفاتيح البيانات](#bp-keys)  
[◎ تحليل الزوج](#bp-pair)  
[🏆 الصفقات القوية](#bp-trades)""", unsafe_allow_html=True)
    st.markdown("---")
    st.caption("واجهة محسّنة · الوظائف الأصلية محفوظة")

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
                <span class="hero-badge-mode">{MODE.upper()}</span>
                <span class="hero-badge-gate">GATE ≥ {MIN_EMIT_CONFIDENCE:.0f}%</span>
            </div>
        </div>""", unsafe_allow_html=True)
    else:
        st.markdown(f"""
        <div class="hero">
            <div class="hero-title">▲ BLACK PYRAMID</div>
            <div class="hero-sub" style="margin-top: 8px;">
                Institutional Analysis Terminal
                <span class="hero-badge">{APP_VERSION}</span>
                <span class="hero-badge-mode">{MODE.upper()}</span>
                <span class="hero-badge-gate">GATE ≥ {MIN_EMIT_CONFIDENCE:.0f}%</span>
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
        if st.button(f"🎯 أعثر على {MAX_STRONG_TRADES} صفقات قوية", width="stretch", key="btn_strong"):
            with st.spinner(f"🔍 جاري البحث عن أفضل {MAX_STRONG_TRADES} صفقات..."):
                st.session_state.strong_trade_result = find_strongest_trades(
                    max_trades=MAX_STRONG_TRADES)
            st.rerun()








st.markdown("""<div style='margin:12px 0;padding:10px 14px;border:1px solid rgba(217,164,65,.16);border-radius:12px;background:#0b1017;display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap'>
<span style='color:#a9b5c6;font-size:.78rem'>● <span style='color:#16c784'>READY · ENGINE STATUS</span></span>
<span style='color:#d7b563;font-size:.78rem'>SMC · MTF · PRICE ACTION · RISK ENGINE</span>
<span style='color:#7f8b9e;font-size:.78rem'>UNIFIED INTELLIGENCE</span></div>""", unsafe_allow_html=True)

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
st.markdown('<div id="bp-market" class="bp-anchor"></div><div class="section-title">📊 تحليل الزوج المختار <span>Single Pair Analysis</span></div>',
            unsafe_allow_html=True)
_pair_names = list(PAIRS.keys())
_selected = st.select_slider("مرّر لاختيار الزوج المطلوب تحليله فقط",
                             options=_pair_names,
                             value=st.session_state.get("selected_pair", _pair_names[0]),
                             key="pair_slider")
st.session_state.selected_pair = _selected
_sel_symbol = PAIRS[_selected]
if st.button(f"🔎 تحليل {_selected} فقط", key="btn_analyze_selected", width="stretch"):
    with st.spinner(f"يتم جلب البيانات وتحليل {_selected}..."):
        _sdf, _source = fetch_analysis_data_with_source(_sel_symbol, _selected)
        if _sdf is not None and len(_sdf) >= 50:
            _spot, _chg = get_spot_price(_sel_symbol)
            if _spot is None:
                _spot = float(_sdf["close"].iloc[-1])
            _result = generate_signal(_sdf, _spot, _selected, _sel_symbol,
                                      skip_external_filters=False)
            _independent = independent_opportunity_engine(_result.get("df", _sdf), _spot, _selected, _sel_symbol, _result.get("mtf_details"))
            _primary = _independent.get("primary")
            if _primary:
                _pl = _primary["levels"]
                _result["signal"] = _primary["direction"]
                _result["candidate_direction"] = _primary["direction"]
                _result["candidate_confidence"] = _primary["confidence"]
                _result["confidence"] = max(safe_float(_result.get("confidence"), 0), _primary["confidence"])
                _result["levels"] = _pl
                _result["execution_status"] = "SIGNAL_READY"
                _result["execution_reason"] = f"{_primary['school']}: {_primary['reason']}"
                _result["trade_grade"] = ("A+" if _primary["confidence"] >= 82 else
                                           "A" if _primary["confidence"] >= 75 else
                                           "B" if _primary["confidence"] >= 68 else "C")
                _result["independent_opportunity"] = _primary
                _result["opportunity_candidates"] = _independent.get("candidates", [])
                _result["opportunity_diagnostics"] = _independent.get("diagnostics", {})
                _result["execution_setup_type"] = _primary["school"]
                _result["execution_plan"] = {
                    "setup_type": _primary["school"], "direction": _primary["direction"],
                    "entry": _primary["entry"], "stop_loss": _pl["stop_loss"],
                    "take_profit_1": _pl["target1"], "take_profit_2": _pl["target2"],
                    "take_profit_3": _pl["target3"], "status": "SIGNAL_READY",
                    "reason": f"{_primary['school']}: {_primary['reason']}"}
            else:
                _result["opportunity_candidates"] = []
                _result["opportunity_diagnostics"] = _independent.get("diagnostics", {})
            _freshness = assess_data_freshness(_sdf.index[-1], max_age_hours=8.0)
            if _freshness["status"] == "STALE":
                _result["signal"] = "WAIT"
                _result["confidence"] = 0.0
                _result["execution_status"] = "WAIT"
                _result["execution_reason"] = (f"DATA_STALE: آخر شمعة أقدم من {_freshness['max_age_hours']:.0f} ساعات "
                                                f"({_freshness['age_hours']:.1f} ساعة)؛ حدّث البيانات قبل اعتماد الإشارة.")
                _result.setdefault("execution_plan", {})["status"] = "WAIT"
                _result["execution_plan"]["reason"] = _result["execution_reason"]
                _result.setdefault("diagnostic_reasons", []).append(_result["execution_reason"])
            st.session_state.selected_pair_analysis = {
                "pair":_selected, "symbol":_sel_symbol, "result":_result,
                "source":_source, "data_time":str(_sdf.index[-1]),
                "analysis_time":datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
                "freshness":_freshness,
                "price":_spot, "change":_chg, "raw_df":_sdf}
        else:
            st.session_state.selected_pair_analysis = {
                "pair":_selected, "error":"تعذر جلب 50 شمعة أو أكثر من مصادر البيانات.",
                "source":_source, "analysis_time":datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")}
        st.rerun()

_pair_analysis = st.session_state.get("selected_pair_analysis")
if _pair_analysis and _pair_analysis.get("pair") == _selected:
    if _pair_analysis.get("error"):
        st.error(_pair_analysis["error"])
        st.caption(f"المصدر الذي تم فحصه: {_pair_analysis.get('source','—')} · وقت المحاولة: {_pair_analysis.get('analysis_time','—')}")
    else:
        _ar = _pair_analysis["result"]
        _al = _ar.get("levels") or {}
        _sig = _ar.get("signal","WAIT")
        _signal_color = "#7cd4a0" if _sig == "BUY" else "#f57a7a" if _sig == "SELL" else "#f5c87a"
        st.markdown(f"""<div style="padding:16px;border:1px solid {_signal_color}66;border-radius:14px;background:{_signal_color}12;">
        <b style="color:{_signal_color};font-size:1.5rem;">{_selected} · {_sig}</b>
        <span style="margin-right:12px;">Confidence {_ar.get('confidence',0):.1f}%</span>
        <span style="margin-right:12px;">Grade {_ar.get('trade_grade','WAIT')}</span></div>""", unsafe_allow_html=True)
        _m1,_m2,_m3,_m4 = st.columns(4)
        _m1.metric("السعر الحالي",fmt_price(_pair_analysis["price"],_selected))
        _m2.metric("BUY Score",f"{_ar.get('buy_score',0):.1f}")
        _m3.metric("SELL Score",f"{_ar.get('sell_score',0):.1f}")
        _m4.metric("تأكيد",f"{_ar.get('confirmation_score',0):.1f}/100")
        _xp = _ar.get("execution_plan", {}) or {}
        _setup_names = {"REVERSAL":"ارتداد", "CONTINUATION":"استمرار الاتجاه", "BREAKOUT":"اختراق وإعادة اختبار", "BACKTEST":"اختبار تاريخي"}
        st.markdown("### 🎯 Unified Trade Plan — خطة الصفقة الموحدة")
        st.write(f"**نوع الفرصة:** {_setup_names.get(_xp.get('setup_type'), _xp.get('setup_type','غير محدد'))} · **القرار:** {_xp.get('status','WAIT')} · **الاتجاه:** {_xp.get('direction',_sig)}")
        if _al:
            _pcols = st.columns(5)
            _pcols[0].metric("Entry", fmt_price(_xp.get("entry"),_selected))
            _pcols[1].metric("Stop Loss", fmt_price(_xp.get("stop_loss"),_selected))
            _pcols[2].metric("TP1", fmt_price(_xp.get("take_profit_1"),_selected))
            _pcols[3].metric("TP2", fmt_price(_xp.get("take_profit_2"),_selected))
            _pcols[4].metric("TP3", fmt_price(_xp.get("take_profit_3"),_selected))
        if _xp.get("status") == "EXECUTE":
            st.success("اجتازت الفرصة بوابة التنفيذ الموحدة. راجع مستويات الدخول والاستوب والأهداف قبل التنفيذ.")
        elif _xp.get("status") == "SIGNAL_READY":
            _ind = _ar.get("independent_opportunity", {}) or {}
            st.success(f"فرصة مستقلة مكتملة من مدرسة {_ind.get('school', 'تحليل مستقلة')} — {_ind.get('reason', _xp.get('reason',''))}. المستويات صالحة تحليليًا؛ حالة الوسيط/السبريد والأخبار تُراجع منفصلًا.")
        else:
            st.warning("لا توجد فرصة مستقلة مكتملة حاليًا: " + str(_xp.get("reason",_ar.get("execution_reason","WAIT"))))
        _independent_selected = _ar.get("independent_opportunity", {}) or {}
        if _independent_selected:
            st.caption(f"مدرسة اكتشاف الفرصة: {_independent_selected.get('school','—')} · {_independent_selected.get('reason','')}")
        _ui = _ar.get("unified_intelligence", {}) or {}; _pa = _ar.get("price_action", {}) or {}
        with st.expander("🧠 V2012 Premium Intelligence — دمج الأدلة والتعارضات", expanded=True):
            _u1,_u2,_u3,_u4 = st.columns(4)
            _u1.metric("Price Action BUY",f"{_ui.get('pa_buy',0):.1f}/100")
            _u2.metric("Price Action SELL",f"{_ui.get('pa_sell',0):.1f}/100")
            _u3.metric("PA Patterns",", ".join(_ui.get("pa_patterns",[])) or "لا يوجد")
            _u4.metric("SMC Sequence",f"{_ui.get('smc_sequence_score',0)}/100")
            st.caption("أوزان الدمج: المحرك الأصلي 82% · Price Action 10% · تسلسل SMC 8%. أضيفت بوابة H4 ومشغّل M15/M5 لتأكيد موقع وتوقيت الدخول.")
            _conflicts=_ui.get("conflicts",[]) or _ui.get("pa_conflicts",[])
            if _conflicts: st.warning("تعارضات: " + " | ".join(_conflicts))
            else: st.success("لا يوجد تعارض رئيسي مكتشف من محرك الدمج.")
            if _ui.get("pa_evidence"): st.write("أدلة Price Action: " + " · ".join(_ui.get("pa_evidence",[])))
        _ec = _ar.get("entry_checklist", {}) or {}
        _htf_gate = (_ar.get("filter_results", {}) or _ar.get("filters", {}) or {}).get("HTF Zone", {}) or {}
        _loc_plan = _htf_gate.get("location_plan", {}) or {}
        if _htf_gate.get("zone") in ("NEAR_SUPPORT", "NEAR_RESISTANCE"):
            st.warning(f"اتجاه الصفقة المرشحة: {_htf_gate.get('direction_candidate', _sig)} — الاتجاه لا يُرفض تلقائيًا؛ التنفيذ محجوب بسبب مستوى H4 المعاكس.")
            st.info(f"خطة التنفيذ البديلة: {_loc_plan.get('message', 'انتظر كسرًا وإعادة اختبار مؤكّدين.')}")
            _lp1, _lp2, _lp3 = st.columns(3)
            _lp1.metric("حالة الكسر M5", "مؤكد" if _loc_plan.get("break_confirmed") else "غير مؤكد")
            _lp2.metric("إعادة الاختبار", "مرصودة" if _loc_plan.get("retest_seen") else "لم تظهر")
            _lp3.metric("رفض سعري", "مؤكد" if _loc_plan.get("rejection_confirmed") else "بانتظار")
            if _loc_plan.get("invalidation"):
                st.caption("إبطال السيناريو: " + str(_loc_plan["invalidation"]))
        with st.expander("🎯 Entry Checklist — Trend / Momentum / Pullback / Trigger", expanded=True):
            _checks = _ec.get("checks", {}) or {}
            _check_cols = st.columns(2)
            for _i, _key in enumerate(("trend", "momentum", "pullback", "trigger")):
                _item = _checks.get(_key, {})
                _passed = bool(_item.get("pass", False))
                with _check_cols[_i % 2]:
                    st.markdown(f"**{'✅' if _passed else '⏳'} {_item.get('label', _key)}**")
                    st.caption(_item.get("detail", "غير متاح"))
            st.metric("Checklist", f"{_ec.get('pass_count',0)}/4", delta="PASS" if _ec.get("passed") else "WAIT — شروط ناقصة")
            if _ec.get("pullback_zone"):
                _pz = _ec["pullback_zone"]
                st.caption(f"منطقة الرجوع الأقرب: {_pz.get('name')} · السعر {fmt_price(_pz.get('price'),_selected)} · المسافة {_pz.get('distance_atr')} ATR")
            if _ec.get("passed") and _ec.get("pass_count",0) >= 4:
                st.success("اكتملت البنود الأربعة في Entry Checklist. وتظل حالة التنفيذ المستقلة ظاهرة بشكل منفصل.")
            elif _ec.get("passed"):
                st.success(f"اجتاز الـ Checklist وفق قاعدة الاستثناء المتوازن ({_ec.get('pass_count',0)}/4). البنود الأربعة لم تكتمل كلها؛ وتظل حالة التنفيذ مستقلة.")
            else:
                st.warning("الدخول محجوب حتى اكتمال الشروط: " + " | ".join(_ec.get("reasons", [])))
        # V2016: explicit gate diagnostics + rejection snapshot log
        _smc_diag = _ar.get("smc_setup", {}) or {}
        _lv_diag = _ar.get("levels", {}) or {}
        _htf_zone_diag = _htf_gate.get("zone", "UNKNOWN")
        _rr1_diag = safe_float(_lv_diag.get("risk_reward_1"), 0.0)
        _rr2_diag = safe_float(_lv_diag.get("risk_reward_2"), 0.0)
        _rr3_diag = safe_float(_lv_diag.get("risk_reward_3"), 0.0)
        with st.expander("🔎 V2016 — تشخيص بوابة الرفض + RR + سجل الإشارات المرفوضة", expanded=(_sig == "WAIT")):
            _dcols = st.columns(4)
            _dcols[0].metric("HTF Zone", str(_htf_zone_diag))
            _dcols[1].metric("SMC Direction", str(_smc_diag.get("direction", "—")))
            _dcols[2].metric("SMC State", str(_smc_diag.get("state", "—")))
            _dcols[3].metric("Checklist", "PASS" if _ec.get("passed") else "WAIT")
            _smc_keys = ("sweep", "displacement", "fvg", "mitigation", "rejection")
            _smc_cols = st.columns(5)
            for _j, _k in enumerate(_smc_keys):
                _smc_cols[_j].metric(_k.upper(), "✅" if bool(_smc_diag.get(_k)) else "❌")
            _rrcols = st.columns(3)
            _rrcols[0].metric("RR TP1", f"1:{_rr1_diag:.2f}" if _rr1_diag else "N/A")
            _rrcols[1].metric("RR TP2 (Gate)", f"1:{_rr2_diag:.2f}" if _rr2_diag else "N/A")
            _rrcols[2].metric("RR TP3", f"1:{_rr3_diag:.2f}" if _rr3_diag else "N/A")
            st.caption(f"Entry: {_lv_diag.get('entry', '—')} | SL: {_lv_diag.get('stop_loss', '—')} | TP2: {_lv_diag.get('target2', '—')} | Levels valid: {bool(_ar.get('levels') is not None)}")
            _htf_msg_diag = _htf_gate.get("msg", _ar.get("filter_block_reason", ""))
            if _sig == "WAIT" or not _htf_gate.get("pass", True):
                st.warning("سبب الرفض/الانتظار: " + str(_htf_msg_diag or _ar.get("block_reason", "غير محدد")))
                if not _smc_diag: st.info("تفاصيل SMC غير متاحة ضمن نتيجة التحليل الحالية.")
            # Snapshot logging (deduplicated per pair, candle timestamp, and gate message)
            if _sig == "WAIT" or not _htf_gate.get("pass", True):
                if "bp_rejected_snapshots" not in st.session_state: st.session_state.bp_rejected_snapshots = []
                _snap_key = f"{_selected}|{_pair_analysis.get('data_time')}|{_htf_msg_diag}|{_smc_diag.get('state')}"
                _existing_keys = {x.get("key") for x in st.session_state.bp_rejected_snapshots}
                if _snap_key not in _existing_keys:
                    st.session_state.bp_rejected_snapshots.append({
                        "key": _snap_key, "time": _pair_analysis.get("analysis_time"), "pair": _selected,
                        "signal": _sig, "price": _pair_analysis.get("price"), "reason": _htf_msg_diag or _ar.get("block_reason", "WAIT"),
                        "htf_zone": _htf_zone_diag, "smc_direction": _smc_diag.get("direction"), "smc_state": _smc_diag.get("state"),
                        "sweep": bool(_smc_diag.get("sweep")), "displacement": bool(_smc_diag.get("displacement")),
                        "fvg": bool(_smc_diag.get("fvg")), "mitigation": bool(_smc_diag.get("mitigation")),
                        "rejection": bool(_smc_diag.get("rejection")), "checklist_pass": bool(_ec.get("passed")),
                        "rr_tp1": _rr1_diag, "rr_tp2": _rr2_diag, "rr_tp3": _rr3_diag,
                        "entry_block_type": ("LOCATION" if _htf_zone_diag in ("NEAR_SUPPORT", "NEAR_RESISTANCE") else "OTHER"),
                        "location_setup": _loc_plan.get("setup"),
                        "location_level": _loc_plan.get("level"),
                        "break_confirmed": bool(_loc_plan.get("break_confirmed")),
                        "retest_seen": bool(_loc_plan.get("retest_seen")),
                        "rejection_confirmed": bool(_loc_plan.get("rejection_confirmed"))})
                st.caption(f"إجمالي اللقطات المسجلة في الجلسة: {len(st.session_state.bp_rejected_snapshots)} — التسجيل لا يتتبع نتيجة السعر المستقبلية بعد.")
                if st.session_state.bp_rejected_snapshots:
                    _tracker_df = pd.DataFrame(st.session_state.bp_rejected_snapshots)
                    st.dataframe(_tracker_df.drop(columns=["key"], errors="ignore"), use_container_width=True, hide_index=True)
                    st.download_button("⬇️ تنزيل سجل الإشارات المرفوضة CSV", _tracker_df.drop(columns=["key"], errors="ignore").to_csv(index=False).encode("utf-8-sig"), file_name="BLACK_PYRAMID_rejected_signals.csv", mime="text/csv")

        _fresh = _pair_analysis.get("freshness", {"status":"UNKNOWN"})
        if _fresh.get("status") == "STALE":
            st.error(f"بيانات قديمة: عمر آخر شمعة {_fresh.get('age_hours')} ساعة. تم تحويل الإشارة إلى WAIT.")
        elif _fresh.get("status") == "FRESH_OR_CURRENT_4H_BAR":
            st.caption(f"حداثة البيانات: {_fresh.get('age_hours')} ساعة · ضمن نافذة شمعة 4H الحالية/الأخيرة")
        else:
            st.warning("تعذر التحقق من حداثة توقيت الشمعة؛ تعامل مع الإشارة بحذر.")
        _diag_reasons = _ar.get("diagnostic_reasons", [])
        with st.expander("🧾 جميع أسباب WAIT / الرفض والتعارضات", expanded=False):
            if _diag_reasons:
                for _reason in _diag_reasons:
                    st.write(f"• {_reason}")
            else:
                st.write("لا توجد موانع مسجلة في التشخيص التفصيلي.")
            st.write("تفسير تعارض SMC:", _ar.get("smc_direction_interpretation", "غير متاح"))
        _meta1,_meta2,_meta3 = st.columns(3)
        _meta1.caption(f"🕒 وقت التحليل: {_pair_analysis['analysis_time']}")
        _meta2.caption(f"📡 المصدر: {_pair_analysis['source']}")
        _meta3.caption(f"🕯️ آخر شمعة: {_pair_analysis['data_time']}")
        _audit = _ar.get("analysis_audit", {}) or {}
        _ac1,_ac2,_ac3 = st.columns(3)
        _ac1.metric("اكتمال التحليل", f"{_audit.get('completeness',0):.1f}%")
        _ac2.metric("SMC Quality", f"{_audit.get('smc_quality',0):.1f}/100")
        _ac3.metric("تقييم التوقيت", f"{_audit.get('temporal_score',0):.1f}/100" if _audit.get('temporal_score') is not None else "غير متاح")
        with st.expander("🧾 تقرير تدقيق جميع أدوات التحليل — ما عمل وما لم يتوفر"):
            _audit_rows=[]
            for _section_name,_section in (_audit.get("sections",{}) or {}).items():
                for _tool_name,_tool_info in (_section or {}).items():
                    _audit_rows.append({"المجموعة":_section_name,"الأداة":_tool_name,
                        "الحالة":_tool_info.get("status","—"),"التفاصيل":_tool_info.get("detail","—"),
                        "الاتجاه":_tool_info.get("bias","—"),"المصدر":_tool_info.get("source","—"),
                        "آخر بيانات":_tool_info.get("data_time","—")})
            if _audit_rows:
                st.dataframe(pd.DataFrame(_audit_rows),hide_index=True,use_container_width=True)
            st.caption("درجة الاكتمال تقيس توافر البيانات والأدوات، ولا تعني نسبة نجاح الصفقة. العناصر غير المتاحة أو غير المنطبقة تظهر صراحة.")
        _setup = _ar.get("smc_setup", {}) or {}
        st.markdown("### 🧩 SMC Setup Engine — تسلسل النموذج")
        _setup_color = "#7cd4a0" if _setup.get("state") == "ENTRY_CONFIRMED" else "#f5c87a" if _setup.get("state","").startswith("WAITING") else "#aab2bd"
        st.markdown(f"<div style='padding:12px;border:1px solid {_setup_color}66;border-radius:12px;background:{_setup_color}12'><b>{_setup.get('label','—')}</b><br>الحالة: {_setup.get('state','—')} · الاتجاه: {_setup.get('direction','—')}</div>", unsafe_allow_html=True)
        _s1,_s2,_s3,_s4,_s5 = st.columns(5)
        _s1.metric("Liquidity Sweep", "✔" if _setup.get("sweep") else "—")
        _s2.metric("Displacement", "✔" if _setup.get("displacement") else "—")
        _s3.metric("FVG", "✔" if _setup.get("fvg") else "—")
        _s4.metric("Mitigation", "✔" if _setup.get("mitigation") else "—")
        _s5.metric("Rejection", "✔" if _setup.get("rejection") else "—")
        if _setup.get("zone_low") is not None and _setup.get("zone_high") is not None:
            st.caption(f"FVG Zone: {_setup.get('zone_low')} – {_setup.get('zone_high')} · Target liquidity: {_setup.get('target','—')}")
        st.caption("تنبيه: محرك النماذج في هذه المرحلة تشخيصي؛ لا يفرض دخولًا ولا يستبدل بوابات التنفيذ وإدارة المخاطر.")

        st.markdown("### 🗺️ SMC Visual Setup Map — خريطة النموذج على الشارت")
        _chart_df = _ar.get("df")
        if _chart_df is None:
            _chart_df = _pair_analysis.get("raw_df")
        render_smc_visual_setup(_chart_df, _setup, _selected)

        st.markdown("### 🧪 اختبار تاريخي لنموذج SMC")
        st.caption("يختبر تسلسل النموذج على بيانات 4 ساعات؛ الدخول عند افتتاح الشمعة التالية لتقليل الانحياز المستقبلي.")
        _bt_period = st.selectbox("فترة الاختبار", ["6mo", "1y", "2y"], index=1,
                                  key=f"smc_bt_period_{_selected}")
        if st.button(f"▶️ تشغيل اختبار SMC على {_selected}", key=f"smc_bt_run_{_selected}", width="stretch"):
            with st.spinner("يتم اختبار النماذج التاريخية..."):
                _bt = backtest_smc_sequence(_sel_symbol, _selected, period=_bt_period, interval="4h")
                st.session_state[f"smc_bt_result_{_selected}"] = _bt
        _bt_saved = st.session_state.get(f"smc_bt_result_{_selected}")
        if _bt_saved:
            if _bt_saved.get("error"):
                st.error(_bt_saved["error"])
            else:
                _bc1,_bc2,_bc3,_bc4 = st.columns(4)
                _bc1.metric("عدد الصفقات", _bt_saved.get("trades",0))
                _bc2.metric("Win Rate", f"{_bt_saved.get('win_rate',0):.1f}%")
                _bc3.metric("صافي R", f"{_bt_saved.get('total_R',0):.2f}R")
                _bc4.metric("Expectancy", f"{_bt_saved.get('expectancy_R',0):.2f}R")
                _bc5,_bc6,_bc7 = st.columns(3)
                _bc5.metric("Profit Factor", f"{_bt_saved.get('profit_factor',0):.2f}")
                _bc6.metric("Max Drawdown", f"{_bt_saved.get('max_drawdown_R',0):.2f}R")
                _bc7.metric("خروج زمني", _bt_saved.get("timeouts",0))
                if _bt_saved.get("trades_log"):
                    st.dataframe(pd.DataFrame(_bt_saved["trades_log"]), hide_index=True, use_container_width=True)
                if _bt_saved.get("note"):
                    st.info(_bt_saved["note"])

        st.markdown("**ملخص الاتجاه والعوامل**")
        _d1,_d2,_d3,_d4 = st.columns(4)
        _d1.metric("MTF",_ar.get("mtf_bias","—"))
        _d2.metric("Weekly",_ar.get("weekly_bias","—"))
        _d3.metric("Regime",_ar.get("regime","—"))
        _d4.metric("Execution",_ar.get("execution_status","—"))
        st.write(f"**Confluence:** {_ar.get('weighted_confluence',0):.1f} · **Confirmation:** {_ar.get('confirmation_score',0):.1f} · **DXY:** {_ar.get('dxy_bias','—')}")
        st.write(f"**Divergence:** {_ar.get('divergence','—')} · **ML:** {_ar.get('ml_status','—')} · **Rate Differential:** {_ar.get('rate_diff',0):.2f}")
        st.markdown("### 🌐 Fundamental Analysis")
        st.write(f"Fundamental BUY: {_ar.get('fund_buy',0):.1f}/100 · Fundamental SELL: {_ar.get('fund_sell',0):.1f}/100")
        _fund_rows = _ar.get("fund_details", []) or []
        if _fund_rows:
            st.dataframe(pd.DataFrame(_fund_rows), hide_index=True, use_container_width=True)
        else:
            st.caption("لا توجد بيانات أساسية كافية لهذا الزوج في التحديث الحالي.")
        _vp = _ar.get("volume_profile", {}) or {}
        st.markdown("### 📊 Volume Profile — M15")
        if _vp.get("available"):
            st.write(f"**POC:** {safe_float(_vp.get('poc'),0):.5f} · **VAH:** {safe_float(_vp.get('vah'),0):.5f} · **VAL:** {safe_float(_vp.get('val'),0):.5f}")
            st.caption(f"المصدر: {_vp.get('source','—')} · مزود البيانات: {_vp.get('data_source','—')} · {_ar.get('volume_profile_message','')}")
        else:
            st.warning(f"Volume Profile غير متاح: {_vp.get('source','بيانات الحجم غير كافية')}")
        _mtfd = _ar.get("mtf_details", {}) or {}
        st.markdown("### 🧭 لوحة الفريمات الزمنية — MTF")
        _mtf_labels = {"H4":"4 ساعات","H1":"ساعة","M15":"15 دقيقة","M5":"5 دقائق"}
        _mtf_rows=[]
        for _tf in ("H4","H1","M15","M5"):
            _td = _mtfd.get(_tf, {})
            if not _td: continue
            _mtf_rows.append({"الفريم":_mtf_labels.get(_tf,_tf),"الاتجاه":_td.get("bias","—"),
                "قوة الهيكل/10":_td.get("strength",0),"Structure":_td.get("structure","—"),
                "BOS/MSS":_td.get("bos_mss","—"),"آخر شمعة":_td.get("data_time","—"),
                "المصدر":_td.get("source","—"),"البيانات": "متاحة" if _td.get("available") else "غير متاحة"})
        if _mtf_rows: st.dataframe(pd.DataFrame(_mtf_rows),hide_index=True,use_container_width=True)
        _cons = _mtfd.get("consensus", {})
        if _cons:
            st.info(f"توافق الفريمات الكبيرة (باستثناء 5M): {_cons.get('bullish',0)} صاعد / {_cons.get('bearish',0)} هابط — {_cons.get('label','—')}. فريم 5 دقائق مخصص لتوقيت الدخول وليس لتغيير الاتجاه الرئيسي.")
        with st.expander("📋 تفاصيل التحليل"):
            st.write("**الأسباب:**")
            st.write(_ar.get("reasons",[]))
            st.write("**التأكيدات:**")
            st.write(_ar.get("confirmation_reasons",[]))
            st.write("**العوائق:**")
            st.write(_ar.get("confirmation_blockers",[]))
            st.write("**الفلاتر:**")
            st.json(_ar.get("filter_results",{}))
            if _al:
                st.markdown("**Trade Plan**")
                _p1,_p2,_p3,_p4 = st.columns(4)
                _p1.metric("SL",fmt_price(_al.get("stop_loss"),_selected))
                _p2.metric("TP1",fmt_price(_al.get("target1"),_selected))
                _p3.metric("TP2",fmt_price(_al.get("target2"),_selected))
                _p4.metric("TP3",fmt_price(_al.get("target3"),_selected))
                st.caption(f"RR: TP1 1:{_al.get('risk_reward_1',0):.2f} · TP2 1:{_al.get('risk_reward_2',0):.2f} · TP3 1:{_al.get('risk_reward_3',0):.2f}")



# ═══════════════════════════════════════════════
# STRONGEST TRADES DISPLAY
# ═══════════════════════════════════════════════
_str_res = st.session_state.get("strong_trade_result")




if _str_res:
    if _str_res.get("status") == "NONE":
        st.markdown('<div id="bp-trades" class="bp-anchor"></div><div class="section-title">🏆 الصفقات القوية</div>',
                    unsafe_allow_html=True)
        _msg = _str_res.get("message", "لا توجد إشارات صالحة الآن.")
        st.warning(f"⏸️ **{_msg}**")
        st.caption(f"البوابة تتطلب: ثقة وتأكيد ≥ {MIN_EMIT_CONFIDENCE:.0f}%، "
                   f"Execution=EXECUTE، واكتمال تحليل ≥ {MIN_ANALYSIS_COMPLETENESS:.0f}%")




    elif _str_res.get("status") == "FOUND":
        _trades = _str_res.get("trades", [])
        _n = len(_trades)
        _n_pass = _str_res.get("n_pass", 0)
        _n_independent = sum(1 for _t in _trades if _t.get("independent_ready"))
        _n_watch = _n - _n_pass - _n_independent




        if _n_independent > 0 and _n_pass == 0:
            _summ_color = "#e6c87c"
            _summ_icon = "⚡"
            _summ_text = f"تم اكتشاف {_n_independent} فرصة مستقلة مكتملة من مدارس التحليل — لا يشترط إجماعها"
        elif _n_pass > 0 and (_n_watch > 0 or _n_independent > 0):
            _summ_color = "#7cd4a0"
            _summ_icon = "🎯"
            _summ_text = (f"**{_n_pass}** عابرة البوابة ✅ · **{_n_independent}** فرص مستقلة · **{_n_watch}** للمراقبة")
        elif _n_pass > 0:
            _summ_color = "#7cd4a0"
            _summ_icon = "🎯"
            _summ_text = f"كل الصفقات ({_n_pass}) عابرة البوابة ✅"
        else:
            _summ_color = "#f5c87a"
            _summ_icon = "⚠️"
            _summ_text = f"لا توجد فرصة مستقلة مكتملة أو صفقة عابرة للبوابة ضمن النتائج الحالية — تم عرض {_n} مرشحات للمراجعة"




        st.markdown(f"""
        <div style="background:{_summ_color}22; padding:14px 20px;
                    border-radius:12px; margin:20px 0;
                    border:2px solid {_summ_color}66;">
            <span style="color:{_summ_color}; font-weight:800; font-size:1.05rem;">
                {_summ_icon} {_summ_text}
            </span>
            <div style="color:#8b95a8; font-size:0.82rem; margin-top:6px;">
                هدف أساسي 300 نقطة سعرية · بوابة الجودة: ثقة وتأكيد ≥ {MIN_EMIT_CONFIDENCE:.0f}% · Execution=EXECUTE · Analysis Coverage ≥ {MIN_ANALYSIS_COMPLETENESS:.0f}%
            </div>
        </div>
        """, unsafe_allow_html=True)




        for idx, t in enumerate(_trades, 1):
            _bp = t["pair"]; _br = t["result"]; _blv = _br["levels"]
            _bsig = _br["signal"]; _bc = _br["confidence"]
            _bprice = t["price"]; _ec = t.get("ec")
            _gate_ok = t.get("gate_ok", False)
            _gate_msg = t.get("gate_msg", "")
            _bacc = "#7cd4a0" if _bsig == "BUY" else "#f57a7a"
            _rank_icon = {1: "🥇", 2: "🥈", 3: "🥉"}.get(idx, f"#{idx}")




            if _gate_ok:
                _badge = (
                    f'<span style="background:#7cd4a022; color:#7cd4a0; '
                    f'padding:4px 12px; border-radius:16px; font-size:0.8rem; '
                    f'font-weight:800; border:1px solid #7cd4a066; margin-left:8px;">'
                    f'✅ عابرة البوابة</span>')
                _border = "#7cd4a0"
                _opacity = "1.0"
            elif t.get("independent_ready"):
                _badge = (
                    f'<span style="background:#e6c87c22; color:#e6c87c; '
                    f'padding:4px 12px; border-radius:16px; font-size:0.8rem; '
                    f'font-weight:800; border:1px solid #e6c87c66; margin-left:8px;>'
                    f'⚡ فرصة مستقلة مكتملة</span>')
                _border = "#e6c87c"
                _opacity = "1.0"
            else:
                _badge = (
                    f'<span style="background:#f5c87a22; color:#f5c87a; '
                    f'padding:4px 12px; border-radius:16px; font-size:0.8rem; '
                    f'font-weight:800; border:1px solid #f5c87a66; margin-left:8px;">'
                    f'⚠️ تحت البوابة — مراقبة فقط</span>')
                _border = "#f5c87a"
                _opacity = "0.92"




            st.markdown(
                f'<div style="margin:24px 0 14px 0; padding:12px 18px; '
                f'background:linear-gradient(90deg, {_bacc}22, transparent); '
                f'border-left:4px solid {_bacc}; border-radius:10px; opacity:{_opacity};">'
                f'<span style="color:{_bacc}; font-size:1.15rem; font-weight:800;">'
                f'{_rank_icon} صفقة #{idx}</span>'
                f'<span style="color:#e8edf5; font-size:1.15rem; font-weight:700; '
                f'margin:0 10px;">— {_bp}</span>'
                f'<span style="color:{_bacc}; font-size:1.1rem; font-weight:800;">'
                f'· {_bsig} · {_bc:.1f}% · {_br["trade_grade"]}</span>'
                f'{_badge}'
                f'</div>',
                unsafe_allow_html=True)




            _bs1, _bs2 = st.columns([1.4, 1.2])
            with _bs1:
                st.markdown(f"""
                <div style="background:linear-gradient(145deg, #0a1a12, #0d1710);
                            padding:22px 18px; border-radius:20px; text-align:center;
                            border:2px solid {_border};
                            box-shadow:0 0 25px {_border}44, 0 12px 30px rgba(0,0,0,0.6);">
                    <div style="color:#7cd4a0; font-size:0.75rem; font-weight:800;
                                letter-spacing:2px;">{_rank_icon} RANK #{idx}</div>
                    <div style="color:#e8edf5; font-size:1.15rem; font-weight:800;
                                margin-top:6px;">{_bp}</div>
                    <div style="font-size:2.8rem; font-weight:900; color:{_bacc};
                                letter-spacing:3px; margin:8px 0; line-height:1;">
                        {_bsig}</div>
                    <div style="color:#c8d2e2; font-size:1rem;">
                        Confidence: <b>{_bc:.1f}%</b></div>
                    <div style="color:{_bacc}; font-size:1rem; font-weight:800;
                                margin-top:6px; letter-spacing:1.5px;">
                        Grade: {_br['trade_grade']}</div>
                </div>""", unsafe_allow_html=True)




            with _bs2:
                st.metric("💵 السعر", fmt_price(_bprice, _bp))
                _trm1,_trm2 = st.columns(2)
                _trm1.metric("اكتمال التحليل", f"{t.get('analysis_completeness',0):.1f}%")
                _trm2.metric("درجة SMC", f"{t.get('smc_quality',0):.1f}/100")
                st.caption(f"MTF {t.get('mtf_conf',0):.1f} · توقيت {t.get('temporal_score',0):.1f} · Composite {t.get('score',0):.1f}")
                if _blv:
                    st.metric("🛑 SL", fmt_price(_blv["stop_loss"], _bp),
                              help=_blv.get("sources", {}).get("sl", ""))
                    st.metric("🎯 TP1", fmt_price(_blv["target1"], _bp),
                              help=_blv.get("sources", {}).get("tp1", ""))
                    st.metric("🎯 TP2", fmt_price(_blv["target2"], _bp),
                              help=_blv.get("sources", {}).get("tp2", ""))
                    st.metric("🎯 TP3", fmt_price(_blv["target3"], _bp),
                              help=_blv.get("sources", {}).get("tp3", ""))




            if _blv:
                _rr1 = _blv["risk_reward_1"]; _rr2 = _blv["risk_reward_2"]
                _rr3 = _blv["risk_reward_3"]
                _src = _blv.get("sources", {})
                st.markdown(
                    f'<div style="margin-top:10px; display:flex; gap:6px; flex-wrap:wrap;">'
                    f'<span style="background:rgba(245,122,122,0.15); padding:5px 12px; '
                    f'border-radius:16px; color:#f57a7a; font-size:0.78rem; '
                    f'border:1px solid rgba(245,122,122,0.35); font-weight:600;">'
                    f'🛑 SL: {_src.get("sl","—")}</span>'
                    f'<span style="background:rgba(230,200,124,0.15); padding:5px 12px; '
                    f'border-radius:16px; color:#e6c87c; font-size:0.78rem; '
                    f'border:1px solid rgba(230,200,124,0.35);">'
                    f'RR1 1:{_rr1:.2f}</span>'
                    f'<span style="background:rgba(124,212,160,0.12); padding:5px 12px; '
                    f'border-radius:16px; color:#7cd4a0; font-size:0.78rem; '
                    f'border:1px solid rgba(124,212,160,0.35);">'
                    f'RR2 1:{_rr2:.2f}</span>'
                    f'<span style="background:rgba(124,212,160,0.12); padding:5px 12px; '
                    f'border-radius:16px; color:#7cd4a0; font-size:0.78rem; '
                    f'border:1px solid rgba(124,212,160,0.35);">'
                    f'RR3 1:{_rr3:.2f}</span>'
                    f'</div>',
                    unsafe_allow_html=True)




                _setup = _br.get("independent_opportunity", {}) or {}
                if _setup:
                    st.markdown(f"**مدرسة الإشارة:** `{_setup.get('school','—')}` · {_setup.get('reason','')}")
                if not _gate_ok and _gate_msg:
                    st.markdown(
                        f'<div style="margin-top:10px; padding:8px 14px; '
                        f'background:#f5c87a18; border-left:3px solid #f5c87a; '
                        f'border-radius:8px; color:#f5c87a; font-size:0.82rem;">'
                        f'ℹ️ <b>حالة التنفيذ:</b> {_gate_msg}</div>',
                        unsafe_allow_html=True)




            st.markdown("---")




else:
    st.markdown('<div class="section-title">🏆 الصفقات القوية</div>',
                unsafe_allow_html=True)
    st.info(f"🎯 اضغط **'أعثر على {MAX_STRONG_TRADES} صفقات قوية'** أعلاه لبدء البحث "
            f"في جميع الأزواج ({len(PAIRS)} زوج). سيتم عرض أفضل {MAX_STRONG_TRADES} "
            f"إشارات (العابرة للبوابة أولاً ثم الأقوى).")








# ═══════════════════════════════════════════════
# FOOTER + STOP
# ═══════════════════════════════════════════════
st.markdown(f"""
<div class="footer-style">
    ▲ BLACK PYRAMID {APP_VERSION} ▲<br>
    {MODE.upper()} Mode · Gate ≥ {MIN_EMIT_CONFIDENCE:.0f}% · Top {MAX_STRONG_TRADES} Trades · Analysis Only
</div>
""", unsafe_allow_html=True)




st.stop()