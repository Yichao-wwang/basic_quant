"""Data pipeline helpers for loading and validating large daily/minute datasets."""
from pathlib import Path
import pandas as pd
import os


def load_daily_parquet(path):
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"daily data not found: {path}")
    df = pd.read_parquet(path)
    # ensure types
    df['date'] = pd.to_datetime(df['date']).dt.date
    return df


def iter_minute_files(minute_dir):
    p = Path(minute_dir)
    if not p.exists():
        raise FileNotFoundError(f"minute data dir not found: {minute_dir}")
    for f in sorted(p.iterdir()):
        if f.suffix in ['.parquet', '.pq', '.csv']:
            yield f


def load_minute_window(minute_dir, dates, window_minutes=60):
    """Load minute data for given dates. Assumes minute files are partitioned by date under minute_dir/DATE.parquet"""
    frames = []
    for d in dates:
        candidate = Path(minute_dir) / f"{d}.parquet"
        if candidate.exists():
            df = pd.read_parquet(candidate)
        else:
            # fallback: try CSV
            csv = Path(minute_dir) / f"{d}.csv"
            if csv.exists():
                df = pd.read_csv(csv, parse_dates=['datetime'])
            else:
                continue
        df['date'] = pd.to_datetime(df['datetime']).dt.date
        # take first `window_minutes` minutes per ticker
        df = df.sort_values(['ticker','datetime']).groupby('ticker').head(window_minutes).reset_index(drop=True)
        frames.append(df)
    if not frames:
        return pd.DataFrame()
    return pd.concat(frames, ignore_index=True)


def sanity_check_daily(df):
    # basic checks
    missing = df.isnull().sum()
    if missing.any():
        print('Warning: missing values in daily data:\n', missing[missing>0])
    # ensure unique ticker-date
    dup = df.duplicated(subset=['ticker','date']).sum()
    if dup:
        raise ValueError(f"Found {dup} duplicate rows for ticker/date in daily data")
    return True
