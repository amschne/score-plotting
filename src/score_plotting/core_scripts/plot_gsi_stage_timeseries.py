#!/usr/bin/env python

"""Plot a scalar GSI metric for several outer loop stages (e.g. O-B at
GSIstage 1 and O-A at GSIstage 3) as a time series from score-db.

The metric is given as a name template with a {stage} field, e.g.

    rms_fit_sst_data_all_GSIstage_{stage}          (gsi_obs_fit_totals)
    penalty_per_ob_obs_summary_uv_GSIstage_{stage} (gsi_obs_summary)
    bias_ozone_omi_aura_GSIstage_{stage}           (gsi_ozone, --level 0)

usage:
    plot_gsi_stage_timeseries.py TEMPLATE --experiment NAME \\
        [--wallclock-start 'YYYY-MM-DD HH:MM:SS'] [--start ...] [--stop ...] \\
        [--stages 1 3] [--usage asm] [--level 0] [--rolling 4] \\
        [--output figure.png]
"""

import argparse

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

DATESTR_FORMAT = '%Y-%m-%d %H:%M:%S'


def metric_names(template, stages):
    return {stage: template.format(stage=stage) for stage in stages}


def stage_label(stage, stages):
    if len(stages) > 1 and stage == min(stages):
        return f'O-B (GSIstage {stage})'
    if len(stages) > 1 and stage == max(stages):
        return f'O-A (GSIstage {stage})'
    return f'GSIstage {stage}'


def request_dict(names, experiment, start, stop, wallclock_start=None,
                 usage=None, level=None):
    """score-db expt_metrics GET request for the metric names"""
    experiment_filter = {'name': {'exact': [experiment]}}
    if wallclock_start is not None:
        experiment_filter['wallclock_start'] = {'exact': wallclock_start}
    filters = {
        'experiment': experiment_filter,
        'metric_types': {'name': {'exact': list(names)}},
        'regions': {'name': {'exact': ['global']}},
        'time_valid': {'from': start, 'to': stop},
    }
    if usage is not None:
        filters['usage'] = {'exact': [usage]}
    if level is not None:
        filters['level'] = {'exact': [str(level)]}
    return {'db_request_name': 'expt_metrics', 'method': 'GET',
            'params': {'datestr_format': DATESTR_FORMAT, 'filters': filters,
                       'ordering': [{'name': 'time_valid',
                                     'order_by': 'asc'}]}}


def get_metrics(request):
    from score_db import score_db_base

    response = score_db_base.handle_request(request)
    if not response.success:
        raise RuntimeError(f'score-db request failed: {response.message} '
                           f'{response.errors}')
    return response.details['records']


def stage_timeseries(records, names):
    """one column per stage, indexed by time_valid (NaN for missing cycles)"""
    stage_of = {name: stage for stage, name in names.items()}
    records = records[records['name'].isin(stage_of)]
    table = records.assign(stage=records['name'].map(stage_of)).pivot_table(
        index='time_valid', columns='stage', values='value', aggfunc='last')
    return table.reindex(columns=list(names)).sort_index()


def plot_stages(table, title, ylabel=None, rolling=1, output=None):
    stages = list(table.columns)
    fig, ax = plt.subplots(figsize=(10, 4))
    for stage in stages:
        series = table[stage]
        if rolling > 1:
            series = series.rolling(rolling, min_periods=1).mean()
        ax.plot(table.index, series, label=stage_label(stage, stages))
    ax.set_title(title)
    if ylabel:
        ax.set_ylabel(ylabel)
    ax.grid(alpha=0.3)
    ax.legend()
    fig.autofmt_xdate()
    if output:
        fig.savefig(output, dpi=150, bbox_inches='tight')
    return fig


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('template',
                        help='metric name with a {stage} field')
    parser.add_argument('--experiment', required=True)
    parser.add_argument('--wallclock-start', default=None)
    parser.add_argument('--start', default='1979-01-01 00:00:00')
    parser.add_argument('--stop', default='2100-01-01 00:00:00')
    parser.add_argument('--stages', type=int, nargs='+', default=[1, 3],
                        help='GSI outer loop stages (default: 1 3)')
    parser.add_argument('--usage', default=None, help='e.g. asm, mon, rej')
    parser.add_argument('--level', default=None,
                        help='level column, e.g. 0 for ozone total column')
    parser.add_argument('--rolling', type=int, default=1,
                        help='rolling mean over this many cycles')
    parser.add_argument('--output', default=None, help='figure file')
    args = parser.parse_args(argv)
    if '{stage}' not in args.template:
        parser.error('template must contain {stage}')
    return args


def main(argv=None):
    args = parse_args(argv)
    names = metric_names(args.template, args.stages)
    request = request_dict(names.values(), args.experiment, args.start,
                           args.stop, args.wallclock_start, args.usage,
                           args.level)
    table = stage_timeseries(get_metrics(request), names)
    if table.dropna(how='all').empty:
        raise SystemExit(f'no data for {list(names.values())}')
    title = f'{args.experiment}: {args.template.format(stage="*")}'
    if args.usage:
        title += f' ({args.usage})'
    if args.level is not None:
        title += f' level {args.level}'
    plot_stages(table, title, rolling=args.rolling,
                output=args.output or
                args.template.format(stage='stages') + '.png')
    return table


if __name__ == '__main__':
    main()
