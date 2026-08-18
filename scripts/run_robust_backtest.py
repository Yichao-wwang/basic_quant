#!/usr/bin/env python3
import argparse
import yaml
from src.engine_robust import run_backtest
import os

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--config', default='config.yaml')
    args = parser.parse_args()
    print('Running backtest with config:', args.config)
    results, nav = run_backtest(args.config)
    print('Results:', results)
    if nav is not None:
        outdir = yaml.safe_load(open(args.config))['output']['results_dir']
        os.makedirs(outdir, exist_ok=True)
        nav.to_csv(os.path.join(outdir, 'nav.csv'), index=False)
        print('Saved nav to', os.path.join(outdir, 'nav.csv'))
