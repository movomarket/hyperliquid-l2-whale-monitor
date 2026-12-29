# Hyperliquid L2 Whale Wall & Funding APR Monitor (`hyperliquid-l2-whale-monitor`)

Zero-dependency Python 3.9+ CLI for monitoring real-time **Hyperliquid L2 resting whale limit walls**, **orderbook imbalance %**, **Open Interest**, and **1-hour annualized Funding APR / squeeze risk** directly from Hyperliquid's public `/info` API—with no API key or authentication required.

Built and maintained by **[Movo Market](https://movo.market)** — a free, zero-login L2 orderflow terminal and quantitative workbench.

## What It Computes

- **Top Resting Bid & Ask Whale Walls**: Scans aggregated Hyperliquid L2 levels (`nSigFigs` 2–5) to surface the largest resting liquidity clusters and their % distance from mid-price.
- **L2 Orderbook Imbalance (%)**: `(Total Bid USD − Total Ask USD) ÷ (Total Bid USD + Total Ask USD)` to quantify passive bid vs. ask skew.
- **Live 1-Hour Funding APR & Squeeze Flags**: Annualizes Hyperliquid's hourly funding (`funding × 24 × 365`) and flags extreme short-squeeze (`<= -40% APR`) or overheated long-flush (`>= +50% APR`) regimes.
- **Open Interest & 24h Volume**: Pulls live notional OI and 24-hour volume per perpetual contract.

## Quick Start (Zero Third-Party Dependencies)

```bash
python3 hl_whale_monitor.py BTC ETH SOL HYPE
```

### Custom Aggregation & JSON Output for Quant Pipelines

```bash
python3 hl_whale_monitor.py BTC HYPE SUI AAVE --sig-figs 4 --min-wall-usd 500000 --json
```

## Free Interactive Web Terminal & Calculators (No Login)

Want synchronized visual L2 depth bars, real-time Binance taker CVD, bar absorption, and Deribit options skew in your browser?

- **[Live BTC-USD Hyperliquid L2 & Binance CVD Terminal](https://movo.market/terminal/btc-usd)** — Real-time whale walls, cross-venue perp basis, and volume profile (works for Top 500 Crypto, e.g. `/terminal/hype-usd`, `/terminal/sol-usd`).
- **[Free Crypto Liquidation Price Calculator](https://movo.market/tools/crypto-liquidation-price-calculator)** — Isolated & Cross margin liquidation price + 2x–25x leverage safety matrix.
- **[Free Perp Position Size & 1R Calculator](https://movo.market/tools/perp-position-size-calculator)** — Exact USD/coin sizing with Hyperliquid & Binance fee presets.
- **[Free Crypto Funding Rate & APR Calculator](https://movo.market/tools/crypto-funding-rate-calculator)** — Compare Hyperliquid 1h vs. Binance 8h carry and squeeze thresholds.
- **[Guide: How to Read Hyperliquid L2 Orderflow & Whale Walls](https://movo.market/guides/hyperliquid-l2-orderflow-whale-walls)**

## Limitations & Support

- Queries Hyperliquid's public unauthenticated `POST https://api.hyperliquid.xyz/info` endpoint (`l2Book` + `metaAndAssetCtxs`); covers Hyperliquid perpetual contracts only and reflects aggregated top-20 depth per `nSigFigs` level.
- Bug reports and feature requests are tracked publicly via GitHub Issues on this repository.

## License

Released under the **MIT License**. For research and educational purposes only—not financial advice.
