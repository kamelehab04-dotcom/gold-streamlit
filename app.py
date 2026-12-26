"""SMC + ICT + Volume Profile trade scanner.

Install:  pip install streamlit yfinance pandas numpy plotly
Run:      streamlit run smc_ict_vp_scanner.py

Spot forex has no volume on Yahoo, so its profile is time-at-price
(how long price stayed at each level). Other markets use real volume.
Analysis only: the score is a checklist, not a win probability.
"""
import numpy as np
import pandas as pd
import plotly.graph_objects as go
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
def load(symbol, period="180d"):
    """Closed 1h candles, indexed in New York time."""
    df = yf.Ticker(symbol).history(period=period, interval="1h", auto_adjust=False)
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
    trend, last_hi, last_lo, blocks, events = 0, None, None, [], []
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
            events.append((i, side, kind))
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
    return trend, blocks, events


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
    now_day = (df.index[-1] + pd.Timedelta("8h")).date()   # candle close + 7h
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


def killzone(at=None):
    hour = (at if at is not None else pd.Timestamp.now(tz="America/New_York")).hour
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
    bias, _, _ = structure(d)
    if bias == 0:
        return None, "no daily bias"
    vp = volume_profile(df)
    if vp is None:
        return None, "no volume data"
    price, a = df.close.iat[-1], atr(df).iat[-1]
    _, blocks, _ = structure(df)
    gaps = fair_value_gaps(df)
    zones = [z for z in blocks if z["side"] == bias and untouched(df, z)]
    if not zones:
        return None, "no fresh order block"

    hi, lo = swings(df)
    range_hi, range_lo = df.high.iloc[-120:].max(), df.low.iloc[-120:].min()
    had_sweep = swept(df, bias, d.iloc[-1])
    kz = killzone(df.index[-1] + pd.Timedelta("1h"))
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
        # a target the price has already passed is not a target any more
        targets = sorted({x for x in levels if (x - entry) * bias >= MIN_RR * risk
                          and (x - price) * bias > 0},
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
            "checks": {k: (pts, bool(ok)) for k, (pts, ok) in checks.items()},
            "kind": z["kind"], "low": z["low"], "high": z["high"],
            "POC": vp["poc"], "VAH": vp["vah"], "VAL": vp["val"],
        }
        if best is None or score > best["Score"]:
            best = setup
    return (best, "ok") if best else (None, "no zone with acceptable risk/reward")


# ---------- trend change / continuation ----------
def rsi(close, n=14):
    diff = close.diff()
    up = diff.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    down = (-diff).clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    return 100 * up / (up + down)


def adx(df, n=14):
    """Trend strength: below about 20 the market is ranging."""
    up, down = df.high.diff(), -df.low.diff()
    plus = up.where((up > down) & (up > 0), 0.0)
    minus = down.where((down > up) & (down > 0), 0.0)
    tr = atr(df, n)
    pdi = plus.ewm(alpha=1 / n, adjust=False).mean() / tr
    mdi = minus.ewm(alpha=1 / n, adjust=False).mean() / tr
    dx = 100 * (pdi - mdi).abs() / (pdi + mdi)
    return dx.ewm(alpha=1 / n, adjust=False).mean()


def four_hour(df):
    h4 = df.resample("4h", offset="1h").agg(
        {"open": "first", "high": "max", "low": "min",
         "close": "last", "volume": "sum"}).dropna()
    now = pd.Timestamp.now(tz="America/New_York")
    return h4[h4.index + pd.Timedelta("4h") <= now]


def trend_report(df):
    """Structure on 1D / 4H / 1H and a plain verdict."""
    if len(df) < 300:
        return None
    frames = {"يومي": daily(df), "4 ساعات": four_hour(df), "ساعة": df}
    state = {}
    for label, f in frames.items():
        trend, _, events = structure(f)
        state[label] = (trend, events[-1][2] if events else None)
    (d, d_kind), (h4, h4_kind), (h1, _) = state.values()
    strength = adx(frames["4 ساعات"]).iat[-1]
    if d == 0:
        verdict, tone = "الاتجاه غير واضح", "flat"
    elif d_kind == "CHoCH":
        verdict, tone = "الاتجاه اليومي اتغير حديثاً", "warn"
    elif h4 == -d:
        verdict, tone = (("تحذير: تغير محتمل", "warn") if h4_kind == "CHoCH"
                         else ("تصحيح عكس الاتجاه", "warn"))
    elif strength < 20:
        verdict, tone = "تذبذب (اتجاه ضعيف)", "flat"
    elif h1 == d:
        verdict, tone = "استمرار الاتجاه", "go"
    else:
        verdict, tone = "تصحيح مؤقت على الساعة", "flat"
    return {"state": state, "verdict": verdict, "tone": tone, "adx": strength,
            "rsi": rsi(df.close).iat[-1]}


def trend_card(name, r):
    arrows = {1: ("▲ صاعد", "up"), -1: ("▼ هابط", "down"), 0: ("— محايد", "")}
    rows = "".join(
        f'<div class="lvl"><span>{label} <small>{kind or ""}</small></span>'
        f'<span class="{arrows[t][1]}">{arrows[t][0]}</span></div>'
        for label, (t, kind) in r["state"].items())
    color = {"go": "#35c2a1", "warn": "#f2b84b", "flat": "#48627e"}[r["tone"]]
    return (f'<div class="card" style="border-color:{color}"><div class="row">'
            f'<b>{name}</b><span class="chip">{r["verdict"]}</span></div>{rows}'
            f'<div class="row"><span>قوة الاتجاه ADX: {r["adx"]:.0f}</span>'
            f'<span>RSI: {r["rsi"]:.0f}</span></div></div>')


# ---------- backtest ----------
EXPIRY, MAX_HOLD, STEP = 24, 120, 4     # candles


def simulate(x, future, cost_pct, expiry=EXPIRY, max_hold=MAX_HOLD):
    """Play one limit order forward. Returns (R or None, candles used)."""
    side = 1 if x["Side"] == "Buy limit" else -1
    entry, stop, target = x["Entry"], x["Stop"], x["TP1"]
    fill, held = None, 0
    for n, c in enumerate(future.itertuples(), 1):
        worst, best = (c.low, c.high) if side == 1 else (c.high, c.low)
        just_filled = False
        if fill is None:
            if (worst - entry) * side <= 0:
                fill = c.open if (c.open - entry) * side < 0 else entry
                just_filled = True
            elif (best - target) * side >= 0 or n >= expiry:
                return None, n                      # cancelled, never filled
            else:
                continue
        held += 1
        out = None
        if (worst - stop) * side <= 0:              # stop first if both touched
            out = c.open if not just_filled and (c.open - stop) * side < 0 else stop
        elif not just_filled and (best - target) * side >= 0:
            out = target
        elif held >= max_hold:
            out = c.close
        if out is not None:
            cost = fill * cost_pct / 100
            return ((out - fill) * side - cost) / abs(entry - stop), n
    return None, len(future)                        # still open: not counted


def backtest(name, df, days, min_score, cost_pct, progress=None):
    """Replay the live scanner; each decision sees only closed candles."""
    start = max(df.index[-1] - pd.Timedelta(days=days), df.index[0] + pd.Timedelta("180d"))
    i = first = df.index.searchsorted(start)
    trades = []
    while i < len(df) - 1:
        now = df.index[i]
        seen = df.iloc[df.index.searchsorted(now - pd.Timedelta("180d")):i + 1]
        x, _ = analyze(name, seen)
        step = STEP
        if x and x["Score"] >= min_score:
            r, used = simulate(x, df.iloc[i + 1:], cost_pct)
            step = used                             # one order at a time
            if r is not None:
                trades.append({"time": now, "side": x["Side"], "score": x["Score"], "R": r,
                               **{k: ok for k, (_, ok) in x["checks"].items()}})
        i += max(step, 1)
        if progress:
            progress.progress(min((i - first) / max(len(df) - first, 1), 1.0))
    return pd.DataFrame(trades)


def backtest_ui():
    with st.expander("اختبار تاريخي (Backtest)"):
        a, b, c, d = st.columns(4)
        name = a.selectbox("السوق", list(MARKETS), key="bt_market")
        days = b.selectbox("المدة (يوم)", [90, 180, 365])
        min_score = c.number_input("أقل تقييم للصفقة", 0, 100, 50, 5)
        cost = d.number_input("السبريد والانزلاق %", 0.0, 1.0, 0.02, 0.01)
        if st.button("ابدأ الاختبار"):
            try:
                df = load(MARKETS[name], "730d")
                if df.empty or df.index[-1] - df.index[0] < pd.Timedelta("200d"):
                    st.error("البيانات التاريخية غير كافية لهذا السوق.")
                    return
                bar = st.progress(0.0)
                st.session_state.bt = (name, days, backtest(name, df, days, min_score, cost, bar))
                bar.empty()
            except Exception as e:
                st.error(f"الاختبار فشل: {e}")
        if "bt" not in st.session_state:
            return
        name, days, t = st.session_state.bt
        st.write(f"**{name}** خلال {days} يوم")
        if t.empty:
            st.info("مفيش صفقات اتفعلت بالشروط دي.")
            return
        equity = t.R.cumsum()
        drawdown = (equity.cummax().clip(lower=0) - equity).max()
        gains, losses = t.R[t.R > 0].sum(), -t.R[t.R < 0].sum()
        m = st.columns(5)
        m[0].metric("عدد الصفقات", len(t))
        m[1].metric("نسبة الرابحة", f"{(t.R > 0).mean():.0%}")
        m[2].metric("الإجمالي (R)", f"{t.R.sum():+.1f}")
        m[3].metric("Profit factor", f"{gains / losses:.2f}" if losses else "-")
        m[4].metric("أقصى تراجع (R)", f"{drawdown:.1f}")
        if len(t) < 30:
            st.warning("أقل من 30 صفقة: العينة صغيرة ومش كفاية للحكم.")
        st.line_chart(pd.Series(equity.values, name="R"))
        rows = [{"الشرط": k,
                 "متوسط R لما يتحقق": t.R[t[k]].mean(), "صفقاته": int(t[k].sum()),
                 "متوسط R لما يغيب": t.R[~t[k]].mean(), "صفقات غيابه": int((~t[k]).sum())}
                for k in t.columns[4:]]
        st.dataframe(pd.DataFrame(rows), hide_index=True)
        st.download_button("تحميل الصفقات CSV", t.to_csv(index=False).encode("utf-8-sig"), "backtest.csv")


# ---------- 15m scalping: sweep > structure shift > FVG ----------
Q_EXPIRY, Q_HOLD, MAX_STOP_PIPS = 8, 48, 25
CRYPTO = ["Bitcoin", "Ethereum"]
MAX_CRYPTO_STOP = 0.025                 # 2.5% of price


@st.cache_data(ttl=120, show_spinner=False)
def load15(symbol):
    df = yf.Ticker(symbol).history(period="60d", interval="15m", auto_adjust=False)
    if df.empty:
        return df
    df.columns = [c.lower() for c in df.columns]
    df = df[["open", "high", "low", "close"]].dropna()
    df.index = df.index.tz_convert("America/New_York")
    now = pd.Timestamp.now(tz="America/New_York")
    return df[df.index + pd.Timedelta("15min") <= now]


def pip_size(name):
    return 0.01 if "JPY" in name else 0.0001


def scalp_signals(name, df, spread, min_stop, rr, crypto_cost=0.05, all_hours=False):
    """Every setup in the data. Each one uses only candles up to its own time."""
    crypto = name in CRYPTO
    pip = 0 if crypto else pip_size(name)
    floor = max(min_stop, spread * 10) * pip          # cost <= 10% of risk
    h1 = df.resample("1h").agg({"open": "first", "high": "max",
                                "low": "min", "close": "last"}).dropna()
    events = structure(h1)[2]
    known = [(h1.index[i] + pd.Timedelta("1h"), side) for i, side, _ in events]
    out, k, bias = [], 0, 0
    o, h, l, c = (df[x].to_numpy() for x in ("open", "high", "low", "close"))
    for i in range(48, len(df)):
        close_time = df.index[i] + pd.Timedelta("15min")
        while k < len(known) and known[k][0] <= close_time:
            bias, k = known[k][1], k + 1
        hour = df.index[i].hour
        if bias == 0 or not (all_hours or 2 <= hour < 5 or 7 <= hour < 10):
            continue
        # a sell is a buy on mirrored prices
        hi, lo, cl = (h, l, c) if bias == 1 else (-l, -h, -c)
        for j in range(i - 1, i - 13, -1):            # the liquidity sweep
            old_low = lo[j - 32:j].min()
            if not (lo[j] < old_low < cl[j]):
                continue
            shift = hi[j - 8:j].max()                 # structure to break
            first_break = cl[i] > shift and not (cl[j:i] > shift).any()
            gaps = [g for g in range(j + 2, i + 1) if lo[g] > hi[g - 2]]
            if first_break and gaps:
                entry = lo[gaps[-1]]
                price, cap = abs(entry), MAX_STOP_PIPS * pip
                if crypto:                            # measured in % of price
                    floor, cap = crypto_cost / 10 * price, MAX_CRYPTO_STOP * price
                risk = max(entry - (lo[j:i + 1].min() - pip), floor)
                if risk <= cap and cl[i] > entry:
                    out.append({"i": i, "Market": name, "time": close_time,
                                "Side": "Buy limit" if bias == 1 else "Sell limit",
                                "Entry": entry * bias,
                                "Stop": (entry - risk) * bias,
                                "TP1": (entry + rr * risk) * bias,
                                "pips": np.nan if crypto else risk / pip,
                                "stop_pct": risk / price * 100})
            break
    return out


def scalp_backtest(name, df, spread, min_stop, rr, crypto_cost=0.05, all_hours=False):
    trades, free_at = [], 0
    for x in scalp_signals(name, df, spread, min_stop, rr, crypto_cost, all_hours):
        if x["i"] < free_at:
            continue
        cost = (crypto_cost if name in CRYPTO
                else spread * pip_size(name) / abs(x["Entry"]) * 100)
        r, used = simulate(x, df.iloc[x["i"] + 1:], cost, Q_EXPIRY, Q_HOLD)
        free_at = x["i"] + used
        if r is not None:
            trades.append({"time": x["time"], "Market": name, "side": x["Side"],
                           "stop_pct": round(x["stop_pct"], 3), "R": r})
    return trades


def still_pending(x, df):
    after = df.iloc[x["i"] + 1:]
    side = 1 if x["Side"] == "Buy limit" else -1
    worst = after.low if side == 1 else after.high
    best = after.high if side == 1 else after.low
    return (len(after) < Q_EXPIRY
            and not ((worst - x["Entry"]) * side <= 0).any()
            and not ((best - x["TP1"]) * side >= 0).any())


def usd_per_pip(name):
    """Value of one pip for one standard lot, in US dollars."""
    quote = name[-3:]
    value = 100_000 * pip_size(name)
    if quote == "USD":
        return value
    pair = f"{quote}/USD" if quote == "GBP" else f"USD/{quote}"
    rate = load15(MARKETS[pair]).close.iat[-1]
    return value * rate if quote == "GBP" else value / rate


def stats(t):
    gains, losses = t.R[t.R > 0].sum(), -t.R[t.R < 0].sum()
    return {"صفقات": len(t), "نسبة الرابحة": f"{(t.R > 0).mean():.0%}" if len(t) else "-",
            "الإجمالي R": round(t.R.sum(), 1),
            "Profit factor": round(gains / losses, 2) if losses else None}


def scalp_ui():
    pairs = st.multiselect("الأزواج", PAIRS + CRYPTO, default=PAIRS + CRYPTO, key="q_all")
    a, b, c = st.columns(3)
    spread = a.number_input("السبريد (نقطة)", 0.0, 10.0, 1.0, 0.1)
    min_stop = b.number_input("أقل وقف (نقطة)", 5, 25, 10)
    rr = c.number_input("الهدف (R)", 1.0, 5.0, 2.0, 0.5)
    crypto_cost = st.number_input("تكلفة الكريبتو % (دخول وخروج)", 0.0, 1.0, 0.05, 0.01)
    a, b = st.columns(2)
    balance = a.number_input("رأس المال $", 50, 10_000_000, 1000, 50)
    risk_pct = b.number_input("المخاطرة %", 0.1, 5.0, 1.0, 0.1)
    live = st.button("ابحث عن صفقات الآن", type="primary", width="stretch")
    test = st.button("اختبر آخر 60 يوم", width="stretch")
    if not (live or test):
        st.info("الصفقات بتظهر في Killzone لندن ونيويورك بس.")
        return
    rows, errors = [], []
    bar = st.progress(0.0)
    for n, name in enumerate(pairs, 1):
        try:
            df = load15(MARKETS[name])
            if live:
                for x in scalp_signals(name, df, spread, min_stop, rr, crypto_cost)[-3:]:
                    if still_pending(x, df):
                        money = balance * risk_pct / 100
                        if name in CRYPTO:            # size in coins
                            lot = np.floor(money / abs(x["Entry"] - x["Stop"]) * 10_000) / 10_000
                            minimum, distance = 0.0001, f'{x["stop_pct"]:.2f}%'
                        else:
                            lot = np.floor(money / (x["pips"] * usd_per_pip(name)) * 100) / 100
                            minimum, distance = 0.01, f'{x["pips"]:.1f} نقطة'
                        rows.append({"الزوج": name, "النوع": x["Side"],
                                     "الدخول": f'{x["Entry"]:.5g}', "الوقف": f'{x["Stop"]:.5g}',
                                     "الهدف": f'{x["TP1"]:.5g}', "مسافة الوقف": distance,
                                     "الحجم (لوت / عملة)": lot if lot >= minimum else "المخاطرة أصغر من أقل لوت"})
            else:
                rows += scalp_backtest(name, df, spread, min_stop, rr, crypto_cost)
        except Exception as e:
            errors.append(f"{name}: {e}")
        bar.progress(n / len(pairs), text=name)
    bar.empty()
    for e in errors:
        st.error(e)
    if not rows:
        st.info("مفيش صفقات بالشروط دي.")
        return
    t = pd.DataFrame(rows)
    if live:
        st.dataframe(t.astype(str), hide_index=True)
        st.warning("راجع الأخبار قبل الدخول، ووقّف بعد خسارتين في اليوم.")
        return
    t = t.sort_values("time")
    cut = t.time.max() - pd.Timedelta("20D")
    st.dataframe(pd.DataFrame([{"الفترة": "أول 40 يوم (تظبيط)", **stats(t[t.time <= cut])},
                               {"الفترة": "آخر 20 يوم (حكم)", **stats(t[t.time > cut])}]),
                 hide_index=True)
    st.line_chart(pd.Series(t.R.cumsum().values, name="R"))
    st.download_button("تحميل الصفقات CSV", t.to_csv(index=False).encode("utf-8-sig"), "scalp.csv")


# ---------- Bitcoin page ----------
def btc_ui():
    cost = st.number_input("التكلفة % (دخول وخروج)", 0.0, 1.0, 0.05, 0.01, key="btc_cost")
    all_hours = st.toggle("ابحث في كل الساعات (مش Killzone بس)", value=True)
    st.button("حدّث", type="primary", width="stretch")
    try:
        h1, m15 = load("BTC-USD"), load15("BTC-USD")
        report, vp = trend_report(h1), volume_profile(h1)
    except Exception as e:
        st.error(f"تعذر تحميل البيانات: {e}")
        return
    if report is None or vp is None or m15.empty:
        st.error("البيانات غير كافية دلوقتي.")
        return
    price = m15.close.iat[-1]
    st.metric(f"BTC/USD - إغلاق {m15.index[-1] + pd.Timedelta('15min'):%H:%M} NY", f"{price:,.0f}")
    html(trend_card("Bitcoin", report))

    zones = [z for z in structure(h1)[1] if untouched(h1, z)]
    below = max((z for z in zones if z["side"] == 1 and z["high"] < price),
                key=lambda z: z["high"], default=None)
    above = min((z for z in zones if z["side"] == -1 and z["low"] > price),
                key=lambda z: z["low"], default=None)
    levels = [("منطقة بيع (ساعة)", f'{above["low"]:,.0f} - {above["high"]:,.0f}' if above else "-"),
              ("أعلى منطقة القيمة VAH", f'{vp["vah"]:,.0f}'),
              ("نقطة التحكم POC", f'{vp["poc"]:,.0f}'),
              ("أسفل منطقة القيمة VAL", f'{vp["val"]:,.0f}'),
              ("منطقة شراء (ساعة)", f'{below["low"]:,.0f} - {below["high"]:,.0f}' if below else "-")]
    html('<div class="card buy">' + "".join(
        f'<div class="lvl"><span>{n}</span><b>{v}</b></div>' for n, v in levels) + "</div>")

    st.subheader("صفقات 15 دقيقة")
    signals = scalp_signals("Bitcoin", m15, 0, 0, 2.0, cost, all_hours)
    pending = [x for x in signals[-3:] if still_pending(x, m15)]
    for x in pending[-1:]:
        st.success(f'{"شراء" if x["Side"] == "Buy limit" else "بيع"} معلّق | دخول {x["Entry"]:,.0f} | '
                   f'وقف {x["Stop"]:,.0f} | هدف {x["TP1"]:,.0f}')
    if not pending:
        st.info("مفيش صفقة معلّقة دلوقتي. استنى وحدّث بعد قفل شمعة 15 دقيقة.")
    d = m15.iloc[-160:]
    fig = go.Figure(go.Candlestick(x=d.index, open=d.open, high=d.high, low=d.low, close=d.close))
    for x in pending[-1:]:
        for key, color in (("Entry", "#f2b84b"), ("Stop", "#f0706a"), ("TP1", "#35c2a1")):
            fig.add_hline(y=x[key], line_color=color, annotation_text=key)
    fig.update_layout(template="plotly_dark", height=420, margin=dict(l=5, r=5, t=10, b=5),
                      xaxis_rangeslider_visible=False)
    st.plotly_chart(fig, width="stretch")

    st.subheader("اختبار آخر 60 يوم")
    rows = []
    for label, every in (("Killzone بس", False), ("كل الساعات", True)):
        t = pd.DataFrame(scalp_backtest("Bitcoin", m15, 0, 0, 2.0, cost, every),
                         columns=["time", "Market", "side", "stop_pct", "R"])
        rows.append({"الوقت": label, **stats(t)})
    st.dataframe(pd.DataFrame(rows), hide_index=True)


# ---------- UI ----------
CSS = """<style>
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Sans+Arabic:wght@400;600;700&display=swap');
.bp{direction:rtl;font-family:'IBM Plex Sans Arabic',Tahoma,sans-serif;color:#eaf1f8}
.head{background:#10243a;border-radius:18px;padding:22px 26px;margin-bottom:14px}
.head h1{margin:0;font-size:1.7rem;color:#eaf1f8;padding:0}
.head p{margin:6px 0 0;color:#a9bdd1}
.board{display:grid;grid-template-columns:repeat(auto-fill,minmax(140px,1fr));gap:8px;margin:8px 0 18px}
.tick{background:#17314c;border-radius:10px;padding:9px 12px}
.tick b{display:block;font-size:1.1rem;direction:ltr;text-align:right}
.tick span{font-size:.8rem;color:#a9bdd1}
.up{color:#4fd1b0!important}.down{color:#ff8a82!important}
.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(290px,1fr));gap:14px}
.card{background:#10243a;border-radius:16px;padding:16px 18px;border-top:4px solid}
.buy{border-color:#35c2a1}.sell{border-color:#f0706a}
.row{display:flex;justify-content:space-between;align-items:center;gap:8px}
.score{height:6px;background:#27435f;border-radius:6px;margin:10px 0 14px}
.score i{display:block;height:6px;border-radius:6px;background:#f2b84b}
.lvl{display:flex;justify-content:space-between;padding:6px 10px;margin:3px 0;border-radius:8px;background:#17314c}
.lvl b{direction:ltr}
.lvl.entry{background:#f2b84b;color:#10243a}
.chip{display:inline-block;padding:3px 10px;margin:3px;border-radius:20px;background:#27435f;font-size:.8rem}
.chip.off{background:transparent;border:1px dashed #48627e;color:#8ea3b9}
</style>"""


def fmt(x):
    return "-" if pd.isna(x) else f"{x:,.6g}"


def html(body):
    st.markdown(f'<div class="bp">{body}</div>', unsafe_allow_html=True)


def card(x):
    buy = x["Side"] == "Buy limit"
    rows = [("الهدف الثاني", x["TP2"], ""), ("الهدف الأول", x["TP1"], ""),
            ("السعر الحالي", x["Price"], ""), ("الدخول", x["Entry"], "entry"),
            ("وقف الخسارة", x["Stop"], "")]
    rows = sorted([r for r in rows if not pd.isna(r[1])], key=lambda r: -r[1])
    ladder = "".join(f'<div class="lvl {c}"><span>{n}</span><b>{fmt(v)}</b></div>'
                     for n, v, c in rows)
    return (f'<div class="card {"buy" if buy else "sell"}"><div class="row">'
            f'<h3 style="margin:0;padding:0;color:#eaf1f8">{x["Market"]}</h3>'
            f'<b class="{"up" if buy else "down"}">{"شراء معلّق" if buy else "بيع معلّق"}</b></div>'
            f'<div class="row"><span>التقييم {x["Score"]}/100</span>'
            f'<span>العائد للمخاطرة 1:{x["R:R"]:.2f}</span></div>'
            f'<div class="score"><i style="width:{x["Score"]}%"></i></div>{ladder}</div>')


def chart(x, df):
    d = df.iloc[-160:]
    when = d.index.strftime("%d/%m %H:%M")
    fig = go.Figure(go.Candlestick(
        x=when, open=d.open, high=d.high, low=d.low, close=d.close,
        increasing_line_color="#35c2a1", decreasing_line_color="#f0706a", name=x["Market"]))
    for n, color in ((50, "#5aa9ff"), (200, "#d98cff")):
        ema = df.close.ewm(span=n, adjust=False).mean().iloc[-160:]
        fig.add_scatter(x=when, y=ema, line=dict(color=color, width=1), name=f"EMA {n}")
    fig.add_hrect(y0=x["low"], y1=x["high"], fillcolor="#f2b84b", opacity=0.18, line_width=0)
    for label, key, color, dash in (
            ("Entry", "Entry", "#f2b84b", "solid"), ("Stop", "Stop", "#f0706a", "solid"),
            ("TP1", "TP1", "#35c2a1", "solid"), ("TP2", "TP2", "#35c2a1", "dash"),
            ("POC", "POC", "#8b7cf6", "dot"), ("VAH", "VAH", "#8ea3b9", "dot"),
            ("VAL", "VAL", "#8ea3b9", "dot")):
        if not pd.isna(x[key]):
            fig.add_hline(y=x[key], line_color=color, line_dash=dash,
                          annotation_text=f"{label} {fmt(x[key])}")
    fig.update_layout(template="plotly_dark", paper_bgcolor="#10243a",
                      plot_bgcolor="#10243a", height=520, showlegend=True, legend=dict(orientation="h"),
                      margin=dict(l=10, r=10, t=20, b=10),
                      xaxis=dict(type="category", nticks=8, rangeslider_visible=False))
    st.plotly_chart(fig, width="stretch")


def scan(names):
    setups, skipped, data = [], [], {}
    bar = st.progress(0.0)
    for n, name in enumerate(names, 1):
        try:
            data[name] = load(MARKETS[name])
            setup, reason = analyze(name, data[name])
        except Exception as e:
            setup, reason = None, f"error: {e}"
        if setup:
            setups.append(setup)
        else:
            skipped.append((name, reason))
        bar.progress(n / len(names), text=name)
    bar.empty()
    return sorted(setups, key=lambda x: -x["Score"]), skipped, data


def main():
    st.set_page_config(page_title="ماسح الصفقات", layout="wide")
    st.markdown(CSS, unsafe_allow_html=True)
    html('<div class="head"><h1>ماسح الصفقات</h1><p>SMC و ICT و Volume Profile على '
         f'الشموع المقفولة. Killzone الآن: {killzone() or "لا يوجد"}</p></div>')
    with st.expander("تحميل بيانات EUR/USD التاريخية"):
        if st.button("جهّز البيانات"):
            for label, period, interval in (("يومي (كل المتاح)", "max", "1d"),
                                            ("ساعة (سنتين)", "730d", "1h"),
                                            ("15 دقيقة (60 يوم)", "60d", "15m")):
                raw = yf.Ticker("EURUSD=X").history(period=period, interval=interval,
                                                    auto_adjust=False)
                if raw.empty:
                    st.warning(f"مفيش بيانات: {label}")
                    continue
                st.session_state[f"csv_{interval}"] = (
                    label, raw[["Open", "High", "Low", "Close"]].to_csv())
        for interval in ("1d", "1h", "15m"):
            if f"csv_{interval}" in st.session_state:
                label, text = st.session_state[f"csv_{interval}"]
                st.download_button(f"تحميل {label}", text, f"eurusd_{interval}.csv",
                                   key=f"dl_{interval}")
    mode = st.radio("الوضع", ["بيتكوين", "15 دقيقة (كل الأسواق)", "الساعة (سوينج)"],
                    horizontal=True)
    if mode == "بيتكوين":
        btc_ui()
        return
    if mode.startswith("15"):
        scalp_ui()
        return
    backtest_ui()
    with st.expander("الإعدادات"):
        names = st.multiselect("الأسواق", list(MARKETS), default=list(MARKETS))
        min_score = st.slider("أقل تقييم", 0, 100, 50, 5)
    if st.button("افحص الأسواق", type="primary", width="stretch"):
        st.session_state.result = scan(names)
    if "result" not in st.session_state:
        st.info("اضغط «افحص الأسواق» لعرض الأسعار والصفقات.")
        return
    setups, skipped, data = st.session_state.result

    ticks = ""
    for name, df in data.items():
        if len(df) < 2:
            continue
        last, t = df.close.iat[-1], df.index[-1]
        before = df.close[df.index <= t - pd.Timedelta("24h")]
        ref = before.iat[-1] if len(before) else df.close.iat[0]
        change = (last / ref - 1) * 100
        ticks += (f'<div class="tick"><span>{name}</span><b>{fmt(last)}</b>'
                  f'<span class="{"up" if change >= 0 else "down"}" dir="ltr">{change:+.2f}%</span>'
                  f'<br><span>إغلاق {t + pd.Timedelta("1h"):%d/%m %H:%M} NY</span></div>')
    st.subheader("الأسعار")
    html(f'<div class="board">{ticks}</div>')

    reports = {n: r for n, df in data.items() if (r := trend_report(df))}
    st.subheader("حالة الاتجاه")
    wanted = st.radio("اعرض", ["الكل", "استمرار", "تغير أو تحذير"], horizontal=True)
    tones = {"الكل": {"go", "warn", "flat"}, "استمرار": {"go"}, "تغير أو تحذير": {"warn"}}
    cards = "".join(trend_card(n, r) for n, r in reports.items() if r["tone"] in tones[wanted])
    if cards:
        html(f'<div class="cards">{cards}</div>')
    else:
        st.info("مفيش أسواق بالحالة دي دلوقتي.")

    good = [x for x in setups if x["Score"] >= min_score]
    st.subheader(f"الصفقات ({len(good)})")
    if good:
        html(f'<div class="cards">{"".join(card(x) for x in good)}</div>')
        st.subheader("التفاصيل")
        name = st.selectbox("اختار السوق", [x["Market"] for x in good])
        x = next(v for v in good if v["Market"] == name)
        chips = "".join(f'<span class="chip {"" if ok else "off"}">{"✓" if ok else "✗"} {k} ({pts})</span>'
                        for k, (pts, ok) in x["checks"].items())
        html(f'<div class="card {"buy" if x["Side"] == "Buy limit" else "sell"}">'
             f'<b>الاتجاه: {reports[name]["verdict"] if name in reports else "-"}</b><br>'
             f'<b>منطقة الأوردر بلوك ({x["kind"]}): </b>'
             f'<span dir="ltr">{fmt(x["low"])} - {fmt(x["high"])}</span><br>{chips}</div>')
        chart(x, data[name])
        table = pd.DataFrame(good).drop(columns=["checks"])
        st.download_button("تحميل CSV", table.to_csv(index=False).encode("utf-8-sig"), "setups.csv")
    else:
        st.info("مفيش صفقات بالتقييم ده دلوقتي. قلّل أقل تقييم أو افحص بعدين.")
    low = [(x["Market"], f'التقييم {x["Score"]} أقل من المطلوب') for x in setups if x["Score"] < min_score]
    if skipped or low:
        with st.expander(f"أسواق من غير صفقة ({len(skipped) + len(low)})"):
            for name, why in skipped + low:
                st.write(f"**{name}**: {why}")


if __name__ == "__main__":
    main()
