#!/usr/bin/env python3
"""Backtest eines Donchian-Ausbruchssystems auf Krypto-Stundendaten.

Eigenstaendig, nur Python-Standardbibliothek. Holt echte Kerzendaten von der
oeffentlichen Binance-Schnittstelle (Fallback: Bybit), rechnet ATR(14)/RMA,
Donchian(20) mit Offset 1 und die Tages-EMA(200) und spielt die in
PromptBacktest.md beschriebenen Varianten durch.

Aufrufe:
    python3 backtest_donchian.py            # CSV-Export + alle Backtest-Laeufe
    python3 backtest_donchian.py --csv-only # nur die Stundenkerzen als CSV
    python3 backtest_donchian.py --no-csv   # nur die Backtest-Laeufe

Ohne Netzzugang zu Binance/Bybit bricht das Skript mit einer klaren Meldung ab.
Es werden grundsaetzlich keine Kurse geschaetzt oder synthetisch erzeugt.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

# --------------------------------------------------------------------------
# Konstanten aus der Aufgabenstellung
# --------------------------------------------------------------------------

ATR_PERIOD = 14
DONCHIAN_PERIOD = 20
DONCHIAN_OFFSET = 1
EMA_PERIOD = 200

HOURLY_WARMUP_BARS = 20        # "zusaetzlich 20 Stunden davor"
DAILY_WARMUP_DAYS = 260        # "ab mindestens 260 Tage vor Testbeginn"

RISK_AMOUNT = 10.0             # Risikobetrag je Trade in Waehrungseinheiten
TARGET_R = 2.0                 # festes Ziel bei 2R
DAILY_LOSS_LIMIT_R = -3.0
WEEKLY_LOSS_LIMIT_R = -6.0

ATR_TRAIL_FACTOR = 2.5
DONCHIAN_TRAIL_LOOKBACK = 10

MS_HOUR = 3_600_000
MS_DAY = 86_400_000
STEP_MS = {"1h": MS_HOUR, "1d": MS_DAY}

CSV_SYMBOLS = ["ETHUSDT", "BTCUSDT"]
CSV_START = "2024-01-01"

# Symbol, von, bis, Richtung
RUNS = [
    ("ETHUSDT", "2025-07-02", "2025-11-02", "long"),
    ("ETHUSDT", "2024-11-01", "2025-02-01", "long"),
    ("ETHUSDT", "2026-01-15", "2026-07-02", "short"),
    ("ETHUSDT", "2025-02-01", "2025-05-01", "short"),
]

STOP_FACTORS_A = [1.3, 1.5, 1.7]
STANDARD_STOP_FACTOR = 1.5

EXIT_MODES = [
    ("fixed_2r", "Fest 2R"),
    ("breakeven_2r", "Break-even + 2R"),
    ("atr_trail", "ATR-Trailing (2,5x)"),
    ("donchian_trail", "Donchian-Trailing (10)"),
]


class DataUnavailable(RuntimeError):
    """Kursdaten konnten nicht abgerufen werden."""


# --------------------------------------------------------------------------
# Zeit-Helfer
# --------------------------------------------------------------------------


def to_ms(date_str: str) -> int:
    dt = datetime.strptime(date_str, "%Y-%m-%d").replace(tzinfo=timezone.utc)
    return int(dt.timestamp() * 1000)


def iso(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def day_key(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).strftime("%Y-%m-%d")


def week_key(ms: int) -> str:
    """ISO-Kalenderwoche, Montag bis Sonntag."""
    dt = datetime.fromtimestamp(ms / 1000, tz=timezone.utc)
    year, week, _ = dt.isocalendar()
    return f"{year}-W{week:02d}"


# --------------------------------------------------------------------------
# Datenabruf
# --------------------------------------------------------------------------


def http_get_json(url: str, timeout: int = 30, retries: int = 4):
    last_error = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "donchian-backtest/1.0"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception as exc:  # noqa: BLE001 - Netzfehler jeder Art
            last_error = exc
            if attempt < retries - 1:
                time.sleep(2 ** attempt)
    raise DataUnavailable(f"{url}\n    -> {type(last_error).__name__}: {last_error}")


def fetch_binance(symbol: str, interval: str, start_ms: int, end_ms: int):
    """Seitenweiser Abruf; startTime wandert auf letzte openTime + 1."""
    out = []
    cursor = start_ms
    while cursor <= end_ms:
        url = (
            "https://api.binance.com/api/v3/klines"
            f"?symbol={symbol}&interval={interval}"
            f"&startTime={cursor}&endTime={end_ms}&limit=1000"
        )
        rows = http_get_json(url)
        if not rows:
            break
        for row in rows:
            open_time = int(row[0])
            if open_time > end_ms:
                break
            out.append((open_time, float(row[1]), float(row[2]), float(row[3]), float(row[4])))
        last_open = int(rows[-1][0])
        if last_open < cursor:
            break
        cursor = last_open + 1
        if len(rows) < 1000:
            break
    return out


def fetch_bybit(symbol: str, interval: str, start_ms: int, end_ms: int):
    """Fallback. Bybit liefert neueste zuerst, deshalb feste Fenster vorwaerts."""
    bybit_interval = {"1h": "60", "1d": "D"}[interval]
    step = STEP_MS[interval]
    out = []
    cursor = start_ms
    while cursor <= end_ms:
        window_end = min(end_ms, cursor + 1000 * step - 1)
        url = (
            "https://api.bybit.com/v5/market/kline"
            f"?category=spot&symbol={symbol}&interval={bybit_interval}"
            f"&start={cursor}&end={window_end}&limit=1000"
        )
        payload = http_get_json(url)
        rows = (payload.get("result") or {}).get("list") or []
        for row in sorted(rows, key=lambda r: int(r[0])):
            open_time = int(row[0])
            if start_ms <= open_time <= end_ms:
                out.append(
                    (open_time, float(row[1]), float(row[2]), float(row[3]), float(row[4]))
                )
        cursor = window_end + 1
    return out


SOURCES = [("Binance", fetch_binance), ("Bybit", fetch_bybit)]

_cache: dict[tuple, list] = {}


def fetch_candles(symbol: str, interval: str, start_ms: int, end_ms: int, cache_dir: str | None):
    """Kerzen holen, dedupliziert und aufsteigend sortiert. Mit Plattencache."""
    key = (symbol, interval, start_ms, end_ms)
    if key in _cache:
        return _cache[key]

    cache_path = None
    if cache_dir:
        os.makedirs(cache_dir, exist_ok=True)
        cache_path = os.path.join(cache_dir, f"{symbol}_{interval}_{start_ms}_{end_ms}.csv")
        if os.path.exists(cache_path):
            candles = read_candles_csv(cache_path)
            _cache[key] = candles
            return candles

    errors = []
    candles = None
    for name, fetcher in SOURCES:
        try:
            candles = fetcher(symbol, interval, start_ms, end_ms)
            if candles:
                print(f"    Quelle {name}: {len(candles)} Kerzen {symbol} {interval}", flush=True)
                break
            errors.append(f"{name}: leere Antwort")
        except DataUnavailable as exc:
            errors.append(f"{name}: {exc}")

    if not candles:
        raise DataUnavailable(
            f"Keine Kursdaten fuer {symbol} {interval} erhaeltlich.\n  " + "\n  ".join(errors)
        )

    seen = {}
    for candle in candles:
        seen[candle[0]] = candle
    candles = [seen[t] for t in sorted(seen)]

    if cache_path:
        write_candles_csv(cache_path, candles)
    _cache[key] = candles
    return candles


# --------------------------------------------------------------------------
# CSV
# --------------------------------------------------------------------------


def write_candles_csv(path: str, candles) -> None:
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["openTime", "open", "high", "low", "close"])
        for open_time, o, h, l, c in candles:
            writer.writerow([iso(open_time), f"{o:.8f}", f"{h:.8f}", f"{l:.8f}", f"{c:.8f}"])


def read_candles_csv(path: str):
    out = []
    with open(path, newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            dt = datetime.strptime(row["openTime"], "%Y-%m-%dT%H:%M:%SZ").replace(
                tzinfo=timezone.utc
            )
            out.append(
                (
                    int(dt.timestamp() * 1000),
                    float(row["open"]),
                    float(row["high"]),
                    float(row["low"]),
                    float(row["close"]),
                )
            )
    return out


def load_hourly_from_csv(symbol: str, directory: str):
    """Stundenkerzen aus einer zuvor exportierten CSV lesen (Offline-Betrieb)."""
    path = os.path.join(directory, f"{symbol}_1h.csv")
    if not os.path.exists(path):
        raise DataUnavailable(f"CSV nicht gefunden: {path}")
    candles = read_candles_csv(path)
    if not candles:
        raise DataUnavailable(f"CSV ist leer: {path}")
    return candles


def daily_from_hourly(hourly):
    """Tageskerzen aus Stundenkerzen aggregieren (UTC-Tage, wie bei Binance).

    Bei luckenloser Stundenreihe ergibt das exakt dieselben OHLC-Werte wie der
    direkte Abruf von interval=1d.
    """
    buckets: dict[int, list] = {}
    counts: dict[int, int] = {}
    for open_time, o, h, l, c in hourly:  # aufsteigend sortiert
        day = open_time - (open_time % MS_DAY)
        if day not in buckets:
            buckets[day] = [day, o, h, l, c]
        else:
            bucket = buckets[day]
            bucket[2] = max(bucket[2], h)
            bucket[3] = min(bucket[3], l)
            bucket[4] = c
        counts[day] = counts.get(day, 0) + 1

    days = sorted(buckets)
    partial = [d for d in days[:-1] if counts[d] != 24]
    if partial:
        print(f"    ! {len(partial)} unvollstaendige(r) Tag(e) beim Aggregieren, "
              f"z.B. {day_key(partial[0])} mit {counts[partial[0]]} Stunden")
    return [tuple(buckets[d]) for d in days]


def report_gaps(candles, interval: str, label: str) -> None:
    """Fehlende Kerzen ausdruecklich melden."""
    step = STEP_MS[interval]
    missing = []
    for prev, cur in zip(candles, candles[1:]):
        gap = cur[0] - prev[0]
        if gap > step:
            missing.append((prev[0], cur[0], gap // step - 1))
    if missing:
        total = sum(m[2] for m in missing)
        print(f"    ! {label}: {len(missing)} Luecke(n), {total} fehlende Kerzen")
        for start, end, count in missing[:10]:
            print(f"      {iso(start)} -> {iso(end)} ({count} fehlend)")
        if len(missing) > 10:
            print(f"      ... {len(missing) - 10} weitere")


def export_hourly_csv(outdir: str, cache_dir: str | None) -> None:
    """Stundenkerzen je Symbol ab CSV_START bis jetzt als CSV sichern."""
    print("=" * 78)
    print(f"CSV-Export der Stundenkerzen ab {CSV_START}")
    print("=" * 78)
    start_ms = to_ms(CSV_START)
    end_ms = int(time.time() * 1000)
    os.makedirs(outdir, exist_ok=True)

    for symbol in CSV_SYMBOLS:
        print(f"  {symbol} ...", flush=True)
        candles = fetch_candles(symbol, "1h", start_ms, end_ms, cache_dir)
        path = os.path.join(outdir, f"{symbol}_1h.csv")
        write_candles_csv(path, candles)
        report_gaps(candles, "1h", f"{symbol} 1h")
        print(
            f"    -> {path} ({len(candles)} Zeilen, "
            f"{iso(candles[0][0])} bis {iso(candles[-1][0])})"
        )
    print()


# --------------------------------------------------------------------------
# Indikatoren
# --------------------------------------------------------------------------


def true_ranges(candles):
    out = []
    for i, (_, _, high, low, _) in enumerate(candles):
        if i == 0:
            out.append(high - low)
        else:
            prev_close = candles[i - 1][4]
            out.append(max(high - low, abs(high - prev_close), abs(prev_close - low)))
    return out


def atr_rma(candles, period: int = ATR_PERIOD):
    """Erster Wert = einfacher Durchschnitt der ersten 14 TR, danach RMA."""
    tr = true_ranges(candles)
    out = [None] * len(candles)
    if len(tr) < period:
        return out
    out[period - 1] = sum(tr[:period]) / period
    for i in range(period, len(tr)):
        out[i] = (out[i - 1] * (period - 1) + tr[i]) / period
    return out


def donchian(candles, period: int = DONCHIAN_PERIOD, offset: int = DONCHIAN_OFFSET):
    """Hoechstes Hoch / tiefstes Tief der Kerzen i-period bis i-offset.

    Die Signalkerze selbst zaehlt nicht mit.
    """
    n = len(candles)
    upper = [None] * n
    lower = [None] * n
    for i in range(period + offset - 1, n):
        window = candles[i - period - offset + 1 : i - offset + 1]
        upper[i] = max(c[2] for c in window)
        lower[i] = min(c[3] for c in window)
    return upper, lower


def ema(values, period: int):
    """Startwert = einfacher Durchschnitt der ersten `period` Werte, k = 2/(period+1)."""
    out = [None] * len(values)
    if len(values) < period:
        return out
    out[period - 1] = sum(values[:period]) / period
    k = 2 / (period + 1)
    for i in range(period, len(values)):
        out[i] = values[i] * k + out[i - 1] * (1 - k)
    return out


def map_daily_ema_to_hourly(hourly, daily, daily_ema):
    """EMA der letzten abgeschlossenen Tageskerze: t_daily + 24h <= t_hourly."""
    out = [None] * len(hourly)
    j = -1
    for i, bar in enumerate(hourly):
        t_hour = bar[0]
        while j + 1 < len(daily) and daily[j + 1][0] + MS_DAY <= t_hour:
            j += 1
        if j >= 0:
            out[i] = daily_ema[j]
    return out


def rolling_min_low(candles, i: int, lookback: int):
    start = max(0, i - lookback + 1)
    return min(c[3] for c in candles[start : i + 1])


def rolling_max_high(candles, i: int, lookback: int):
    start = max(0, i - lookback + 1)
    return max(c[2] for c in candles[start : i + 1])


# --------------------------------------------------------------------------
# Backtest
# --------------------------------------------------------------------------


def backtest(
    hourly,
    atr,
    upper,
    lower,
    ema_hourly,
    start_ms: int,
    end_ms: int,
    direction: str,
    stop_factor: float,
    exit_mode: str,
):
    """Ein Durchlauf. Gibt die Liste der Trades zurueck."""
    is_long = direction == "long"
    has_target = exit_mode in ("fixed_2r", "breakeven_2r")

    trades = []
    closed_r_by_day: dict[str, float] = {}
    closed_r_by_week: dict[str, float] = {}
    pos = None

    for i, (t, _o, high, low, close) in enumerate(hourly):
        if t < start_ms or t > end_ms:
            continue

        # 1. Ausstieg pruefen - erst ab der Kerze NACH dem Einstieg
        if pos is not None and i > pos["entry_i"]:
            exit_price = None
            reason = None
            if is_long:
                stop_hit = low <= pos["stop"]
                target_hit = has_target and high >= pos["target"]
            else:
                stop_hit = high >= pos["stop"]
                target_hit = has_target and low <= pos["target"]

            # Stop und Ziel in derselben Kerze: konservativ gilt der Stop zuerst.
            if stop_hit:
                exit_price, reason = pos["stop"], "stop"
            elif target_hit:
                exit_price, reason = pos["target"], "ziel"

            if exit_price is not None:
                pos.update(exit_i=i, exit_t=t, exit_price=exit_price, exit_reason=reason)
                trade = close_position(pos, is_long)
                trades.append(trade)
                closed_r_by_day[day_key(t)] = closed_r_by_day.get(day_key(t), 0.0) + trade["r"]
                closed_r_by_week[week_key(t)] = (
                    closed_r_by_week.get(week_key(t), 0.0) + trade["r"]
                )
                pos = None

        # 2. Stop nachziehen - nach der Kerze, niemals zurueck
        if pos is not None and i > pos["entry_i"]:
            update_stop(pos, hourly, atr, i, is_long, exit_mode)

        # 3. Einstieg pruefen - am Stundenschluss
        if pos is None:
            if closed_r_by_day.get(day_key(t), 0.0) <= DAILY_LOSS_LIMIT_R:
                continue
            if closed_r_by_week.get(week_key(t), 0.0) <= WEEKLY_LOSS_LIMIT_R:
                continue
            if atr[i] is None or upper[i] is None or ema_hourly[i] is None or atr[i] <= 0:
                continue

            if is_long:
                signal = close > upper[i] and close > ema_hourly[i]
            else:
                signal = close < lower[i] and close < ema_hourly[i]
            if not signal:
                continue

            r_unit = stop_factor * atr[i]
            entry = close
            pos = {
                "entry_i": i,
                "entry_t": t,
                "entry": entry,
                "atr": atr[i],
                "r_unit": r_unit,
                "size": RISK_AMOUNT / r_unit,
                "stop": entry - r_unit if is_long else entry + r_unit,
                "target": (entry + TARGET_R * r_unit if is_long else entry - TARGET_R * r_unit)
                if has_target
                else None,
                "extreme": high if is_long else low,
                "be_armed": False,
            }

    # Am Ende offene Position zum letzten Schlusskurs glattstellen (klar markiert).
    if pos is not None:
        last_i = max(
            i for i, bar in enumerate(hourly) if start_ms <= bar[0] <= end_ms
        )
        pos.update(
            exit_i=last_i,
            exit_t=hourly[last_i][0],
            exit_price=hourly[last_i][4],
            exit_reason="offen_am_ende",
        )
        trades.append(close_position(pos, is_long))

    return trades


def update_stop(pos, hourly, atr, i: int, is_long: bool, exit_mode: str) -> None:
    high, low = hourly[i][2], hourly[i][3]

    if exit_mode == "breakeven_2r":
        if not pos["be_armed"]:
            reached_1r = (
                high >= pos["entry"] + pos["r_unit"]
                if is_long
                else low <= pos["entry"] - pos["r_unit"]
            )
            if reached_1r:
                pos["stop"] = max(pos["stop"], pos["entry"]) if is_long else min(
                    pos["stop"], pos["entry"]
                )
                pos["be_armed"] = True

    elif exit_mode == "atr_trail":
        pos["extreme"] = max(pos["extreme"], high) if is_long else min(pos["extreme"], low)
        if atr[i] is not None:
            if is_long:
                pos["stop"] = max(pos["stop"], pos["extreme"] - ATR_TRAIL_FACTOR * atr[i])
            else:
                pos["stop"] = min(pos["stop"], pos["extreme"] + ATR_TRAIL_FACTOR * atr[i])

    elif exit_mode == "donchian_trail":
        if is_long:
            pos["stop"] = max(pos["stop"], rolling_min_low(hourly, i, DONCHIAN_TRAIL_LOOKBACK))
        else:
            pos["stop"] = min(pos["stop"], rolling_max_high(hourly, i, DONCHIAN_TRAIL_LOOKBACK))


def close_position(pos, is_long: bool) -> dict:
    diff = pos["exit_price"] - pos["entry"]
    r = (diff if is_long else -diff) / pos["r_unit"]
    return {
        "entry_t": pos["entry_t"],
        "entry": pos["entry"],
        "atr": pos["atr"],
        "r_unit": pos["r_unit"],
        "stop_initial": pos["entry"] - pos["r_unit"] if is_long else pos["entry"] + pos["r_unit"],
        "target": pos["target"],
        "size": pos["size"],
        "exit_t": pos["exit_t"],
        "exit_price": pos["exit_price"],
        "exit_reason": pos["exit_reason"],
        "hours": pos["exit_i"] - pos["entry_i"],
        "r": r,
    }


# --------------------------------------------------------------------------
# Auswertung
# --------------------------------------------------------------------------


def summarize(trades) -> dict:
    n = len(trades)
    if n == 0:
        return {
            "sum_r": 0.0, "n": 0, "hit": 0.0, "expectancy": 0.0,
            "avg_win": 0.0, "avg_loss": 0.0, "max_win": 0.0,
            "hours_win": 0.0, "hours_loss": 0.0,
        }
    wins = [t for t in trades if t["r"] > 0]
    losses = [t for t in trades if t["r"] <= 0]
    sum_r = sum(t["r"] for t in trades)
    return {
        "sum_r": sum_r,
        "n": n,
        "hit": 100.0 * len(wins) / n,
        "expectancy": sum_r / n,
        "avg_win": sum(t["r"] for t in wins) / len(wins) if wins else 0.0,
        "avg_loss": sum(t["r"] for t in losses) / len(losses) if losses else 0.0,
        "max_win": max((t["r"] for t in trades), default=0.0),
        "hours_win": sum(t["hours"] for t in wins) / len(wins) if wins else 0.0,
        "hours_loss": sum(t["hours"] for t in losses) / len(losses) if losses else 0.0,
    }


HEADER = (
    f"{'Variante':<24}{'Summe R':>9}{'Trades':>8}{'Treffer%':>10}{'EW/Trade':>10}"
    f"{'O Gewinn':>10}{'O Verlust':>11}{'Max Gew':>9}{'O h Gew':>9}{'O h Verl':>10}"
)


def print_row(label: str, s: dict) -> None:
    print(
        f"{label:<24}{s['sum_r']:>9.2f}{s['n']:>8d}{s['hit']:>10.1f}{s['expectancy']:>10.3f}"
        f"{s['avg_win']:>10.2f}{s['avg_loss']:>11.2f}{s['max_win']:>9.2f}"
        f"{s['hours_win']:>9.1f}{s['hours_loss']:>10.1f}"
    )


def print_trade_list(trades) -> None:
    print(
        f"  {'Einstieg (UTC)':<21}{'Einstieg':>12}{'ATR':>10}{'Stop':>12}"
        f"{'Ziel':>12}{'Dauer h':>9}{'Ergebnis R':>12}  Grund"
    )
    print("  " + "-" * 96)
    for t in trades:
        target = f"{t['target']:.2f}" if t["target"] is not None else "-"
        print(
            f"  {iso(t['entry_t']):<21}{t['entry']:>12.2f}{t['atr']:>10.2f}"
            f"{t['stop_initial']:>12.2f}{target:>12}{t['hours']:>9d}{t['r']:>12.3f}"
            f"  {t['exit_reason']}"
        )


# --------------------------------------------------------------------------
# Durchlaeufe
# --------------------------------------------------------------------------


def prepare(symbol: str, start: str, end: str, cache_dir: str | None,
            csv_dir: str | None = None):
    start_ms, end_ms = to_ms(start), to_ms(end)
    hourly_start = start_ms - HOURLY_WARMUP_BARS * MS_HOUR
    daily_start = start_ms - DAILY_WARMUP_DAYS * MS_DAY

    if csv_dir:
        # Offline: alles aus der Stunden-CSV, Tageskerzen daraus aggregiert.
        full = load_hourly_from_csv(symbol, csv_dir)
        if full[0][0] > daily_start:
            raise DataUnavailable(
                f"CSV {symbol} beginnt {iso(full[0][0])}, fuer die Tages-EMA(200) "
                f"werden Daten ab {iso(daily_start)} gebraucht."
            )
        if full[-1][0] < end_ms:
            raise DataUnavailable(
                f"CSV {symbol} endet {iso(full[-1][0])}, benoetigt bis {iso(end_ms)}."
            )
        hourly = [c for c in full if hourly_start <= c[0] <= end_ms]
        daily = [c for c in daily_from_hourly(full) if daily_start <= c[0] <= end_ms]
    else:
        hourly = fetch_candles(symbol, "1h", hourly_start, end_ms, cache_dir)
        daily = fetch_candles(symbol, "1d", daily_start, end_ms, cache_dir)

    expected_hours = (end_ms - hourly_start) // MS_HOUR + 1
    if len(hourly) < expected_hours:
        print(f"    ! Unvollstaendig: {len(hourly)} von {expected_hours} erwarteten Stundenkerzen")
    report_gaps(hourly, "1h", f"{symbol} 1h")
    if len(daily) < EMA_PERIOD:
        raise DataUnavailable(
            f"Nur {len(daily)} Tageskerzen fuer {symbol} - EMA(200) nicht berechenbar."
        )

    atr = atr_rma(hourly)
    upper, lower = donchian(hourly)
    daily_ema = ema([c[4] for c in daily], EMA_PERIOD)
    ema_hourly = map_daily_ema_to_hourly(hourly, daily, daily_ema)
    return hourly, atr, upper, lower, ema_hourly, start_ms, end_ms


def run_all(cache_dir: str | None, csv_dir: str | None = None) -> None:
    for symbol, start, end, direction in RUNS:
        print("=" * 78)
        print(f"{symbol}  {start} bis {end}  Richtung: {direction}")
        print("=" * 78)
        data = prepare(symbol, start, end, cache_dir, csv_dir)

        print("\nVergleich A - Stop-Faktoren (Ziel jeweils fest 2R)")
        print(HEADER)
        for factor in STOP_FACTORS_A:
            trades = backtest(*data, direction=direction, stop_factor=factor,
                              exit_mode="fixed_2r")
            print_row(f"Stop {factor:.1f} x ATR", summarize(trades))

        print(f"\nVergleich B - Ausstiegsregeln (Stop fest {STANDARD_STOP_FACTOR} x ATR)")
        print(HEADER)
        standard_trades = None
        for mode, label in EXIT_MODES:
            trades = backtest(*data, direction=direction,
                              stop_factor=STANDARD_STOP_FACTOR, exit_mode=mode)
            print_row(label, summarize(trades))
            if mode == "fixed_2r":
                standard_trades = trades

        print(f"\nTrade-Liste Standardfall ({STANDARD_STOP_FACTOR} x ATR, festes 2R-Ziel)")
        if standard_trades:
            print_trade_list(standard_trades)
            forced = [t for t in standard_trades if t["exit_reason"] == "offen_am_ende"]
            if forced:
                print(f"  Hinweis: {len(forced)} Position(en) am Periodenende glattgestellt.")
        else:
            print("  Keine Trades.")
        print()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv-only", action="store_true", help="nur CSV-Export")
    parser.add_argument("--no-csv", action="store_true", help="CSV-Export ueberspringen")
    parser.add_argument("--outdir", default=".", help="Zielordner der CSV-Dateien")
    parser.add_argument("--cache-dir", default="./.candle_cache",
                        help="Cache-Ordner ('' schaltet den Cache ab)")
    parser.add_argument("--from-csv", metavar="ORDNER",
                        help="offline rechnen: Stundenkerzen aus <SYMBOL>_1h.csv lesen, "
                             "Tageskerzen daraus aggregieren, kein Netzzugriff")
    args = parser.parse_args()
    cache_dir = args.cache_dir or None

    try:
        if args.from_csv:
            run_all(None, args.from_csv)
            return 0
        if not args.no_csv:
            export_hourly_csv(args.outdir, cache_dir)
        if not args.csv_only:
            run_all(cache_dir)
    except DataUnavailable as exc:
        print("\nABBRUCH: Kursdaten sind nicht erreichbar.", file=sys.stderr)
        print(f"{exc}\n", file=sys.stderr)
        print("Es wurden keine Zahlen geschaetzt oder erfunden.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
