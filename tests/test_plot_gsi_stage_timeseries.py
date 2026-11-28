"""Offline tests for plot_gsi_stage_timeseries.py (no score-db needed)."""

from datetime import datetime

import pandas as pd

from score_plotting.core_scripts import plot_gsi_stage_timeseries as pgst

TEMPLATE = 'rms_fit_sst_data_all_GSIstage_{stage}'
NAMES = pgst.metric_names(TEMPLATE, [1, 3])


def records():
    t0, t1 = datetime(2020, 1, 1, 0), datetime(2020, 1, 1, 6)
    return pd.DataFrame({
        'name': [NAMES[1], NAMES[3], NAMES[1], NAMES[3], 'other'],
        'time_valid': [t0, t0, t1, t1, t0],
        'value': [0.5, 0.4, 0.6, 0.45, 9.],
    })


def test_request_filters_names_usage_and_level():
    request = pgst.request_dict(NAMES.values(), 'scout', '2020-01-01 00:00:00',
                                '2020-02-01 00:00:00', usage='asm', level=0)
    filters = request['params']['filters']

    assert request['db_request_name'] == 'expt_metrics'
    assert filters['metric_types']['name']['exact'] == [
        'rms_fit_sst_data_all_GSIstage_1', 'rms_fit_sst_data_all_GSIstage_3']
    assert filters['experiment'] == {'name': {'exact': ['scout']}}
    assert filters['usage'] == {'exact': ['asm']}
    assert filters['level'] == {'exact': ['0']}


def test_stage_timeseries_has_one_column_per_stage():
    table = pgst.stage_timeseries(records(), NAMES)

    assert list(table.columns) == [1, 3]
    assert table[1].tolist() == [0.5, 0.6]
    assert table[3].tolist() == [0.4, 0.45]


def test_plot_labels_omb_and_oma(tmp_path):
    output = tmp_path / 'fig.png'
    fig = pgst.plot_stages(pgst.stage_timeseries(records(), NAMES), 'title',
                           rolling=2, output=output)

    labels = [line.get_label() for line in fig.axes[0].get_lines()]
    assert labels == ['O-B (GSIstage 1)', 'O-A (GSIstage 3)']
    assert output.stat().st_size > 0
