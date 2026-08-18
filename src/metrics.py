"""Metrics and utility functions for backtesting results."""
import numpy as np
import pandas as pd


def compute_returns(nav_series):
    returns = nav_series.pct_change().fillna(0)
    return returns


def annualize_return(returns, periods_per_year=252*240):
    # if returns are per-minute use periods_per_year large; caller should supply appropriate value
    mean = returns.mean()
    return (1 + mean) ** periods_per_year - 1


def annualized_vol(returns, periods_per_year=252*240):
    return returns.std() * np.sqrt(periods_per_year)


def sharpe(returns, riskfree=0.0, periods_per_year=252*240):
    ar = annualize_return(returns, periods_per_year)
    av = annualized_vol(returns, periods_per_year)
    if av == 0:
        return np.nan
    return (ar - riskfree) / av


def max_drawdown(nav_series):
    roll_max = nav_series.cummax()
    drawdown = (nav_series - roll_max) / roll_max
    return drawdown.min()


def information_coefficient(factor_series, forward_returns):
    # compute daily cross-sectional Pearson correlation between factor and forward returns
    merged = pd.merge(factor_series, forward_returns, on=['date','ticker'])
    if merged.empty:
        return np.nan
    return merged.groupby('date').apply(lambda g: g['factor'].corr(g['fut_ret'])).mean()
