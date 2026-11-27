"""Copyright 2026 NOAA
All rights reserved.

Plot the GSI minimization diagnostics stored by score-monitoring
(db_gsi_minimization.py, score-db metrics gsi_<statistic>_outer_loop_<n>)
for one experiment: cost and gradient reduction and the number of inner
iterations of each outer loop. Cycles in which GSI reported a step size
"probable error" or a penalty increase are marked with red lines.

    python plot_gsi_minimization.py EXPERIMENT 'WALLCLOCK START' \\
        'YYYY-MM-DD HH:MM:SS' 'YYYY-MM-DD HH:MM:SS' [-o OUTPUT_DIR]
"""

import argparse
import os

import pandas as pd
from matplotlib import pyplot as plt

DATESTR = '%Y-%m-%d %H:%M:%S'
OUTER_LOOPS = (1, 2)
PANELS = (('cost_reduction', 'final / initial cost'),
          ('gradient_reduction', 'final / initial gradient'),
          ('inner_iterations', 'inner iterations'))
ALERTS = ('probable_error', 'penalty_increase')


def get_metric(experiment, wallclock_start, stat, outer_loop, start, end):
    """Return one gsi_minimization metric as a time series."""
    from score_db.expt_metrics import ExptMetricRequest

    request = {
        'name': 'expt_metrics', 'method': 'GET',
        'params': {
            'datestr_format': DATESTR,
            'filters': {
                'experiment': {'name': {'exact': experiment},
                               'wallclock_start': {'from': wallclock_start,
                                                   'to': wallclock_start}},
                'metric_types': {
                    'name': {'exact': [f'gsi_{stat}_outer_loop_{outer_loop}']},
                    'measurement_type': {'exact': ['gsi_minimization']},
                    'stat_type': {'exact': [stat]}},
                'regions': {'rgs_name': {'exact': ['global']}},
                'time_valid': {'from': start, 'to': end}},
            'ordering': [{'name': 'time_valid', 'order_by': 'asc'}]}}
    records = ExptMetricRequest(request).submit().details.get('records')
    if records is None or len(records) == 0:
        return pd.Series(dtype=float)
    records = records.drop_duplicates(subset='time_valid', keep='last')
    return pd.Series(records['value'].values,
                     index=pd.to_datetime(records['time_valid'])).astype(float)


def alert_cycles(series_list):
    """Cycles in which any of the given 0/1 alert series is set."""
    flagged = [series.index[series > 0] for series in series_list]
    return sorted(set().union(*flagged)) if flagged else []


def plot(experiment, wallclock_start, start, end, output_dir='.'):
    fig, axes = plt.subplots(len(PANELS), 1, sharex=True,
                             figsize=(8, 2.2 * len(PANELS)))
    alerts = alert_cycles([
        get_metric(experiment, wallclock_start, stat, loop, start, end)
        for stat in ALERTS for loop in OUTER_LOOPS])
    for ax, (stat, label) in zip(axes, PANELS):
        for loop in OUTER_LOOPS:
            series = get_metric(experiment, wallclock_start, stat, loop, start, end)
            ax.plot(series.index, series.values, lw=0.8,
                    label=f'outer loop {loop}')
        for cycle in alerts:
            ax.axvline(cycle, color='red', lw=0.6, alpha=0.6)
        ax.set_ylabel(label)
        ax.spines['top'].set_visible(False)
        ax.spines['right'].set_visible(False)
    axes[0].legend(loc='upper right')
    axes[0].set_title(f'{experiment}: GSI minimization'
                      + (f' (red: {len(alerts)} cycle(s) with GSI '
                         'minimization warnings)' if alerts else ''))
    fig.autofmt_xdate()
    fig.tight_layout()
    path = os.path.join(output_dir, f'gsi_minimization_{experiment}.png')
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[1])
    parser.add_argument('experiment')
    parser.add_argument('wallclock_start', help=DATESTR)
    parser.add_argument('start', help=DATESTR)
    parser.add_argument('end', help=DATESTR)
    parser.add_argument('-o', '--output-dir', default='.')
    args = parser.parse_args()
    print(plot(args.experiment, args.wallclock_start, args.start, args.end,
               args.output_dir))


if __name__ == '__main__':
    main()
