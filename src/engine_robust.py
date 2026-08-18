"""A robust engine skeleton: orchestrates factor calculation, ranking, execution-window loading and metrics aggregation.
This file is intentionally high-level; heavy lifting is in data_pipeline and metrics.
"""
import os
import yaml
import pandas as pd
from pathlib import Path

from src.data_pipeline import load_daily_parquet, load_minute_window, sanity_check_daily
from src.metrics import compute_returns, sharpe, max_drawdown


def run_backtest(cfg_path):
    cfg = yaml.safe_load(open(cfg_path))
    daily = load_daily_parquet(cfg['data']['daily_path'])
    sanity_check_daily(daily)

    # build universe
    if cfg['universe']['type'] == 'top_by_marketcap':
        # latest date in daily
        latest = daily['date'].max()
        top = daily[daily['date'] == latest].sort_values('market_cap', ascending=False).head(cfg['universe']['n'])
        universe = list(top['ticker'].unique())
    else:
        universe = daily['ticker'].unique().tolist()

    # prepare rebalance dates (intersection of daily dates and minute files if by_rebalance_day)
    dates = sorted(daily['date'].unique())
    # for steady evaluation, use dates within config period
    start = pd.to_datetime(cfg['period']['start']).date()
    end = pd.to_datetime(cfg['period']['end']).date()
    trade_dates = [d for d in dates if (d >= start and d <= end)]

    # for performance, load minute windows only for rebalance days
    minute_window_mode = cfg['data'].get('minute_window_mode', 'by_rebalance_day')

    nav = []
    cash = 1.0
    positions = {}

    for d in trade_dates:
        # compute factor: simple momentum over lookback using last available daily close
        lookback = cfg['factors']['lookback_days']
        # build factor table at prev close
        prev = d
        factor_date = pd.to_datetime(d) - pd.Timedelta(days=1)
        # naive approach: compute for all tickers using groupby
        df_hist = daily.copy()
        df_hist['date'] = pd.to_datetime(df_hist['date'])
        idx = df_hist['date'] <= factor_date
        recent = df_hist[idx].copy()
        # compute pct change over lookback
        recent = recent.sort_values(['ticker','date'])
        recent['mom'] = recent.groupby('ticker')['close'].apply(lambda x: x.pct_change(lookback))
        latest = recent.groupby('ticker').tail(1).dropna(subset=['mom'])
        latest = latest.sort_values('mom', ascending=False)
        picks = list(latest['ticker'].head(cfg['factors']['top_n']))

        # load minute windows for this date
        minute_df = load_minute_window(cfg['data']['minute_path'], [d], window_minutes=cfg['execution']['execution_window_minutes'])
        if minute_df.empty:
            continue

        # simplified equal allocation
        alloc = cash / max(1, len(picks))
        # entry at first minute
        entry_prices = {}
        for t in picks:
            t_min = minute_df[minute_df['ticker'] == t]
            if t_min.empty:
                continue
            price = t_min.iloc[0]['price']
            qty = alloc / price
            positions[t] = qty
            entry_prices[t] = price
            cash -= qty * price

        # mark to market across window
        minute_df = minute_df.sort_values('datetime')
        for _, row in minute_df.iterrows():
            mv = cash
            for t, qty in positions.items():
                p = minute_df[(minute_df['ticker'] == t) & (minute_df['datetime'] <= row['datetime'])]
                if p.empty:
                    price = entry_prices.get(t, float('nan'))
                else:
                    price = p.iloc[-1]['price']
                mv += qty * price
            nav.append({'datetime': row['datetime'], 'nav': mv})

        # close at last minute
        for t, qty in list(positions.items()):
            t_min = minute_df[minute_df['ticker'] == t]
            if t_min.empty:
                continue
            price = t_min.iloc[-1]['price']
            cash += qty * price
            del positions[t]

    if not nav:
        return {'error': 'no trades'}, None

    nav_df = pd.DataFrame(nav).drop_duplicates('datetime').sort_values('datetime')
    nav_df['nav'] = nav_df['nav'] / nav_df['nav'].iloc[0]

    # compute metrics (minute-level returns)
    nav_series = nav_df.set_index('datetime')['nav']
    rets = compute_returns(nav_series)
    # here we assume minute returns; set periods_per_year accordingly: 252 trading days * ~240 minutes
    periods_per_year = 252 * 240
    s = sharpe(rets, periods_per_year=periods_per_year)
    mdd = max_drawdown(nav_series)

    results = {
        'start': str(nav_df['datetime'].iloc[0]),
        'end': str(nav_df['datetime'].iloc[-1]),
        'points': len(nav_df),
        'sharpe': float(s),
        'max_drawdown': float(mdd)
    }

    return results, nav_df
