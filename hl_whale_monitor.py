#!/usr/bin/env python3
"""
hyperliquid-l2-whale-monitor — Zero-dependency Hyperliquid L2 Orderbook Whale Wall & Funding APR CLI.

Queries Hyperliquid's public `/info` API (`l2Book` and `metaAndAssetCtxs`, no API key required)
and computes:
  - Top resting Bid & Ask Whale Walls (price, USD notional, distance % from mid)
  - L2 Orderbook Imbalance % (total bid notional vs. total ask notional)
  - Top-of-book spread (bps) & live Mark/Mid price
  - Real-time 1-hour Funding Rate, Annualized Funding APR %, Open Interest ($M), and Squeeze Risk flags

Live interactive L2 Whale Walls, Binance CVD & Liquidation Calculator (free, no login):
  https://movo.market/terminal/btc-usd
  https://movo.market/tools/crypto-liquidation-price-calculator
  https://movo.market/tools/crypto-funding-rate-calculator

License: MIT
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.request
from typing import Any

HL_INFO_URL = "https://api.hyperliquid.xyz/info"


def _hl_post(payload: dict[str, Any]) -> Any:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        HL_INFO_URL,
        data=data,
        headers={
            "Content-Type": "application/json",
            "User-Agent": "MovoMarketHLMonitor/1.0 (+https://movo.market)",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_perp_contexts() -> dict[str, dict[str, Any]]:
    raw = _hl_post({"type": "metaAndAssetCtxs"})
    if not isinstance(raw, list) or len(raw) < 2:
        return {}
    universe = (raw[0] or {}).get("universe") or []
    ctxs = raw[1] or []
    out: dict[str, dict[str, Any]] = {}
    for meta, ctx in zip(universe, ctxs):
        coin = str((meta or {}).get("name") or "").upper()
        if coin and isinstance(ctx, dict):
            out[coin] = ctx
    return out


def analyze_coin(
    coin: str,
    ctx: dict[str, Any],
    n_sig_figs: int = 4,
    top_n: int = 3,
    min_wall_usd: float = 100_000.0,
) -> dict[str, Any]:
    c = coin.strip().upper().replace("-USD", "")
    book = _hl_post({"type": "l2Book", "coin": c, "nSigFigs": n_sig_figs})
    levels = book.get("levels") if isinstance(book, dict) else None
    if not isinstance(levels, list) or len(levels) < 2:
        raise ValueError(f"Empty L2 book returned for '{c}'")

    raw_bids, raw_asks = levels[0] or [], levels[1] or []
    bids = [
        {"price": float(lv["px"]), "size": float(lv["sz"]), "notional_usd": float(lv["px"]) * float(lv["sz"])}
        for lv in raw_bids
        if lv.get("px") and lv.get("sz")
    ]
    asks = [
        {"price": float(lv["px"]), "size": float(lv["sz"]), "notional_usd": float(lv["px"]) * float(lv["sz"])}
        for lv in raw_asks
        if lv.get("px") and lv.get("sz")
    ]
    if not bids or not asks:
        raise ValueError(f"Insufficient L2 depth for '{c}'")

    best_bid = bids[0]["price"]
    best_ask = asks[0]["price"]
    mid = (best_bid + best_ask) / 2.0
    spread_bps = ((best_ask - best_bid) / mid) * 10_000.0 if mid > 0 else 0.0

    total_bid_usd = sum(b["notional_usd"] for b in bids)
    total_ask_usd = sum(a["notional_usd"] for a in asks)
    denom = total_bid_usd + total_ask_usd
    imbalance_pct = ((total_bid_usd - total_ask_usd) / denom * 100.0) if denom > 0 else 0.0

    top_bids = sorted(bids, key=lambda x: x["notional_usd"], reverse=True)[:top_n]
    top_asks = sorted(asks, key=lambda x: x["notional_usd"], reverse=True)[:top_n]
    for b in top_bids:
        b["dist_pct"] = round(((b["price"] - mid) / mid) * 100.0, 3)
        b["is_whale_wall"] = b["notional_usd"] >= min_wall_usd
    for a in top_asks:
        a["dist_pct"] = round(((a["price"] - mid) / mid) * 100.0, 3)
        a["is_whale_wall"] = a["notional_usd"] >= min_wall_usd

    funding_1h = float(ctx.get("funding") or 0.0)
    funding_apr_pct = funding_1h * 24.0 * 365.0 * 100.0
    mark_px = float(ctx.get("markPx") or mid)
    oi_coins = float(ctx.get("openInterest") or 0.0)
    oi_usd = oi_coins * mark_px
    vol_24h_usd = float(ctx.get("dayNtlVlm") or 0.0)

    squeeze_flag = "NORMAL"
    if funding_apr_pct <= -40.0:
        squeeze_flag = "CROWDED_SHORT_SQUEEZE_RISK"
    elif funding_apr_pct >= 50.0:
        squeeze_flag = "OVERHEATED_LONG_FLUSH_RISK"

    return {
        "coin": c,
        "symbol": f"{c}-USD",
        "mid_price": round(mid, 4 if mid < 10 else 2),
        "spread_bps": round(spread_bps, 2),
        "total_bid_usd": round(total_bid_usd, 2),
        "total_ask_usd": round(total_ask_usd, 2),
        "imbalance_pct": round(imbalance_pct, 2),
        "funding_1h_pct": round(funding_1h * 100.0, 5),
        "funding_apr_pct": round(funding_apr_pct, 2),
        "open_interest_usd": round(oi_usd, 2),
        "volume_24h_usd": round(vol_24h_usd, 2),
        "squeeze_flag": squeeze_flag,
        "top_bid_walls": top_bids,
        "top_ask_walls": top_asks,
        "live_terminal": f"https://movo.market/terminal/{c.lower()}-usd",
        "liquidation_calculator": f"https://movo.market/tools/crypto-liquidation-price-calculator?symbol={c}-USD",
    }


def _fmt_usd(v: float) -> str:
    if v >= 1e9:
        return f"${v / 1e9:.2f}B"
    if v >= 1e6:
        return f"${v / 1e6:.2f}M"
    if v >= 1e3:
        return f"${v / 1e3:.0f}K"
    return f"${v:.0f}"


def _fmt_px(v: float) -> str:
    if v >= 1000:
        return f"${v:,.1f}"
    if v >= 1:
        return f"${v:,.2f}"
    return f"${v:.4f}"


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Monitor live Hyperliquid L2 resting whale walls, orderbook imbalance & 1h funding APR."
    )
    parser.add_argument("coins", nargs="*", default=["BTC", "ETH", "SOL", "HYPE"], help="Perp coins (default: BTC ETH SOL HYPE)")
    parser.add_argument("--sig-figs", type=int, default=4, choices=[2, 3, 4, 5], help="L2 price aggregation sig-figs (default: 4)")
    parser.add_argument("--min-wall-usd", type=float, default=250_000.0, help="Threshold in USD to flag a whale wall")
    parser.add_argument("--json", action="store_true", help="Output structured JSON")
    args = parser.parse_args()

    ctxs = fetch_perp_contexts()
    rows: list[dict[str, Any]] = []
    for coin in args.coins:
        c = coin.strip().upper().replace("-USD", "")
        try:
            rows.append(analyze_coin(c, ctxs.get(c) or {}, n_sig_figs=args.sig_figs, min_wall_usd=args.min_wall_usd))
        except Exception as exc:
            print(f"[ERROR] {c}: {exc}", file=sys.stderr)

    if args.json:
        print(json.dumps(rows, indent=2))
        return 0

    if not rows:
        return 1

    print(
        f"{'COIN':<6} {'MID PRICE':>11} {'L2 IMB':>8} {'FUND APR':>10} {'OI($)':>9} "
        f"{'TOP BID WALL':>22} {'TOP ASK WALL':>22}"
    )
    print("-" * 94)
    for r in rows:
        tb = r["top_bid_walls"][0]
        ta = r["top_ask_walls"][0]
        tb_s = f"{_fmt_px(tb['price'])} ({_fmt_usd(tb['notional_usd'])})"
        ta_s = f"{_fmt_px(ta['price'])} ({_fmt_usd(ta['notional_usd'])})"
        print(
            f"{r['coin']:<6} {_fmt_px(r['mid_price']):>11} {r['imbalance_pct']:>+7.1f}% "
            f"{r['funding_apr_pct']:>+9.1f}% {_fmt_usd(r['open_interest_usd']):>9} {tb_s:>22} {ta_s:>22}"
        )
        if r["squeeze_flag"] != "NORMAL":
            print(f"   -> ALERT [{r['squeeze_flag']}] Funding {r['funding_apr_pct']:+.1f}% APR | {r['live_terminal']}")

    print("\nInteractive live L2 orderbook, Binance CVD & Liquidation Calculator: https://movo.market/terminal/btc-usd")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
