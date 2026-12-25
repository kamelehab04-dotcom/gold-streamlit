"""SMC + ICT + Volume Profile trade scanner.

Install:  pip install streamlit yfinance pandas numpy
Run:      streamlit run smc_ict_vp_scanner.py

Spot forex has no volume on Yahoo, so its profile is time-at-price
(how long price stayed at each level). Other markets use real volume.
Analysis only: the score is a checklist, not a win probability.
"""
import numpy as np
import pandas as pd
import streamlit as st
import yfinance as yf

PAIRS = ["EUR/USD", "GBP/USD", "USD/JPY", "USD/CHF", "AUD/USD",
         "USD/CAD", "NZD/USD", "EUR/JPY", "GBP/JPY", "EUR/GBP"]
MARKETS = {p: p.replace("/", "") + "=X" for p in PAIRS}
MARKETS |= {
    "Gold (GC)": "GC=F", "Silver (SI)": "SI=F", "Nasdaq (NQ)": "NQ=F",
    "S&P 500 (ES)": "ES=F", "Bitcoin": "BTC-USD", "Ethereum": "ETH-USD",
}
SWING = 3              # bars on each side that confirm a swing
VP_BARS, VP_BINS = 240, 60
MAX_ENTRY_ATR = 3.0    # ignore zones farther than this from price
MAX_RISK_ATR = 2.0     # ignore stops wider than this
MIN_RR = 1.5


# ---------- data ----------
@st.cache_data(ttl=300, show_spinner=False)
def load(symbol):
    """Closed 1h candles, indexed in New York time."""
    df = yf.Ticker(symbol).history(period="180d", interval="1h", auto_adjust=False)
    if df.empty:
        return df
    df.columns = [c.lower() for c in df.columns]
    df = df[["open", "high", "low", "close", "volume"]].dropna()
    df.index = df.index.tz_convert("America/New_York")
    if symbol.endswith("=X"):
        df["volume"] = 1.0             # time-at-price profile
    now = pd.Timestamp.now(tz="America/New_York")
    return df[df.index + pd.Timedelta("1h") <= now]


def atr(df, n=14):
    prev = df.close.shift()
    tr = pd.concat([df.high - df.low, (df.high - prev).abs(),
                    (df.low - prev).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / n, adjust=False).mean()


# ---------- SMC ----------
def swings(df):
    """Positions of swing highs and lows (confirmed SWING bars later)."""
    w = 2 * SWING + 1
    hi = df.high == df.high.rolling(w, center=True).max()
    lo = df.low == df.low.rolling(w, center=True).min()
    return np.flatnonzero(hi), np.flatnonzero(lo)


def structure(df):
    """Trend (+1/-1) from breaks of structure, plus order blocks."""
    hi, lo = swings(df)
    o, h, l, c = (df[k].to_numpy() for k in ("open", "high", "low", "close"))
    trend, last_hi, last_lo, blocks = 0, None, None, []
    hi_set, lo_set = set(hi), set(lo)
    for i in range(len(df)):
        j = i - SWING                      # swing that is confirmed now
        if j in hi_set:
            last_hi = j
        if j in lo_set:
            last_lo = j
        for side, ref in ((1, last_hi), (-1, last_lo)):
            if ref is None:
                continue
            level = h[ref] if side == 1 else l[ref]
            if (c[i] - level) * side <= 0:
                continue
            kind = "CHoCH" if trend == -side else "BOS"
            trend = side
            # last opposite candle before the break
            for k in range(i - 1, max(ref - 10, -1), -1):
                if (c[k] - o[k]) * side < 0:
                    blocks.append(dict(side=side, low=l[k], high=h[k],
                                       born=i, kind=kind))
                    break
            if side == 1:
                last_hi = None
            else:
                last_lo = None
    return trend, blocks


def untouched(df, zone):
    """True if price has not returned to the zone since it formed."""
    after = df.iloc[zone["born"] + 1:]
    if zone["side"] == 1:
        return not (after.low <= zone["high"]).any()
    return not (after.high >= zone["low"]).any()


def fair_value_gaps(df):
    gaps = []
    h, l = df.high.to_numpy(), df.low.to_numpy()
    for i in range(2, len(df)):
        if l[i] > h[i - 2]:
            gaps.append(dict(side=1, low=h[i - 2], high=l[i], born=i))
        elif h[i] < l[i - 2]:
            gaps.append(dict(side=-1, low=h[i], high=l[i - 2], born=i))
    return gaps


# ---------- ICT ----------
def daily(df):
    """Trading days roll at 17:00 New York; the unfinished day is dropped."""
    day = (df.index + pd.Timedelta("7h")).date
    d = df.groupby(day).agg({"open": "first", "high": "max", "low": "min",
                             "close": "last", "volume": "sum"})
    now_day = (pd.Timestamp.now(tz="America/New_York") + pd.Timedelta("7h")).date()
    return d[d.index < now_day]


def swept(df, side, prev_day, bars=24):
    """Stop hunt: wick through old liquidity, close back inside."""
    hi, lo = swings(df)
    levels = [prev_day.low if side == 1 else prev_day.high]
    idx, col = (lo, "low") if side == 1 else (hi, "high")
    levels += [df[col].iat[i] for i in idx if i < len(df) - bars][-3:]
    recent = df.iloc[-bars:]
    for level in levels:
        if side == 1 and ((recent.low < level) & (recent.close > level)).any():
            return True
        if side == -1 and ((recent.high > level) & (recent.close < level)).any():
            return True
    return False


def killzone():
    hour = pd.Timestamp.now(tz="America/New_York").hour
    if 2 <= hour < 5:
        return "London"
    if 7 <= hour < 10:
        return "New York"
    return None


# ---------- volume profile ----------
def volume_profile(df):
    """POC and 70% value area; each bar's volume is spread over its range."""
    d = df.iloc[-VP_BARS:]
    edges = np.linspace(d.low.min(), d.high.max(), VP_BINS + 1)
    vol = np.zeros(VP_BINS)
    for low, high, v in zip(d.low, d.high, d.volume):
        a = np.clip(np.searchsorted(edges, low, "right") - 1, 0, VP_BINS - 1)
        b = np.clip(np.searchsorted(edges, high, "left"), a + 1, VP_BINS)
        vol[a:b] += v / (b - a)
    if vol.sum() == 0:
        return None
    poc = int(vol.argmax())
    lo = hi = poc
    while vol[lo:hi + 1].sum() < 0.70 * vol.sum():
        below = vol[lo - 1] if lo > 0 else -1
        above = vol[hi + 1] if hi < VP_BINS - 1 else -1
        if above >= below:
            hi += 1
        else:
            lo -= 1
    return {"poc": (edges[poc] + edges[poc + 1]) / 2,
            "val": edges[lo], "vah": edges[hi + 1]}


# ---------- setups ----------
def analyze(name, df):
    """Return (best setup or None, reason)."""
    if len(df) < 300:
        return None, "not enough data"
    d = daily(df)
    bias, _ = structure(d)
    if bias == 0:
        return None, "no daily bias"
    vp = volume_profile(df)
    if vp is None:
        return None, "no volume data"
    price, a = df.close.iat[-1], atr(df).iat[-1]
    _, blocks = structure(df)
    gaps = fair_value_gaps(df)
    zones = [z for z in blocks if z["side"] == bias and untouched(df, z)]
    if not zones:
        return None, "no fresh order block"

    hi, lo = swings(df)
    range_hi, range_lo = df.high.iloc[-120:].max(), df.low.iloc[-120:].min()
    had_sweep = swept(df, bias, d.iloc[-1])
    kz = killzone()
    best = None
    for z in zones:
        entry = z["high"] if bias == 1 else z["low"]
        stop = (z["low"] - 0.25 * a) if bias == 1 else (z["high"] + 0.25 * a)
        risk = abs(entry - stop)
        distance = (price - entry) * bias
        if not (0 < distance <= MAX_ENTRY_ATR * a) or risk > MAX_RISK_ATR * a:
            continue

        # targets: opposing liquidity and value-area levels
        idx, col = (hi, "high") if bias == 1 else (lo, "low")
        levels = []
        for i in idx:
            level = df[col].iat[i]
            later = df[col].iloc[i + 1:]
            if not ((later - level) * bias >= 0).any():      # not yet taken
                levels.append(level)
        levels += [d.high.iat[-1] if bias == 1 else d.low.iat[-1],
                   vp["poc"], vp["vah"] if bias == 1 else vp["val"]]
        targets = sorted({x for x in levels if (x - entry) * bias >= MIN_RR * risk},
                         key=lambda x: (x - entry) * bias)
        if not targets:
            continue

        position = (entry - range_lo) / (range_hi - range_lo)
        depth = 1 - position if bias == 1 else position   # pullback depth
        value_edge = vp["val"] if bias == 1 else vp["vah"]
        checks = {
            "FVG": (20, any(g["side"] == bias and g["low"] <= z["high"]
                            and g["high"] >= z["low"]
                            and abs(g["born"] - z["born"]) <= 10 for g in gaps)),
            "Sweep": (20, had_sweep),
            "Discount/Premium": (15, depth > 0.5),
            "OTE": (15, 0.62 <= depth <= 0.79),
            "Volume level": (20, min(abs(entry - vp["poc"]),
                                     abs(entry - value_edge)) <= 0.75 * a),
            "Killzone": (10, kz is not None),
        }
        score = sum(points for points, ok in checks.values() if ok)
        setup = {
            "Market": name, "Side": "Buy limit" if bias == 1 else "Sell limit",
            "Score": score, "Price": price, "Entry": entry, "Stop": stop,
            "TP1": targets[0], "TP2": targets[1] if len(targets) > 1 else np.nan,
            "R:R": round(abs(targets[0] - entry) / risk, 2),
            "Why": ", ".join([z["kind"] + " OB"] +
                             [k for k, (_, ok) in checks.items() if ok]),
            "POC": vp["poc"], "VAH": vp["vah"], "VAL": vp["val"],
        }
        if best is None or score > best["Score"]:
            best = setup
    return (best, "ok") if best else (None, "no zone with acceptable risk/reward")


# ---------- UI ----------
def main():
    st.set_page_config(page_title="SMC / ICT / VP Scanner", layout="wide")
    st.title("SMC · ICT · Volume Profile scanner")
    with st.sidebar:
        chosen = st.multiselect("Markets", list(MARKETS), default=list(MARKETS))
        min_score = st.slider("Minimum score", 0, 100, 50, 5)
    st.caption(f"Killzone now: {killzone() or 'none'}. Closed 1h candles, "
               "daily bias. Forex is spot (time-based profile); "
               "gold, silver and indices are futures.")
    if not st.button("Scan markets", type="primary"):
        return

    setups, skipped = [], []
    for name in chosen:
        try:
            setup, reason = analyze(name, load(MARKETS[name]))
        except Exception as e:
            setup, reason = None, f"error: {e}"
        if setup and setup["Score"] >= min_score:
            setups.append(setup)
        else:
            skipped.append({"Market": name,
                            "Reason": "score too low" if setup else reason})

    if setups:
        table = pd.DataFrame(setups).sort_values("Score", ascending=False)
        price_cols = ["Price", "Entry", "Stop", "TP1", "TP2", "POC", "VAH", "VAL"]
        st.dataframe(
            table.style.format({c: "{:,.6g}" for c in price_cols} | {"R:R": "{:.2f}"},
                               na_rep="-"),
            hide_index=True, width="stretch")
        st.download_button("Download CSV", table.to_csv(index=False), "setups.csv")
    else:
        st.info("No setups meet your rules now. Lower the minimum score or scan later.")
    if skipped:
        with st.expander(f"Markets without a setup ({len(skipped)})"):
            st.dataframe(pd.DataFrame(skipped), hide_index=True)


if __name__ == "__main__":
    main()
