"""Stage 2 streams search coordinates without replacing saved results."""
import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from types import SimpleNamespace
from unittest.mock import Mock
import numpy as np
import pytest
from PySide6 import QtCore as C, QtWidgets as W
from hals_studio.ui.process_workspace import ProcessWorkspace
from hals_studio.ui.plotting.process_renderers import draw_harmonic_degree


@pytest.fixture
def workspace(tmp_path):
    app = W.QApplication.instance() or W.QApplication([])
    owner = SimpleNamespace(settings=C.QSettings(str(tmp_path/'ui.ini'), C.QSettings.IniFormat),
                            project_path=None, dataset_label=W.QLabel(), worker=None,
                            export_workspace=None, pool=Mock(), show_documentation=Mock())
    view = ProcessWorkspace(owner)
    view.select_stage(2)
    yield view
    view.job = False
    view.close()
    app.processEvents()


def schedule_result():
    f = np.array([0., 20., 40., 80., 1000.])
    cfg = dict(N_grid=10, press_frequencies_hz=f, press_lf_orders=np.array([0, 6, 5, 3, 0]),
               press_plan=dict(search_cap=7, radius_m=.4, speed=343., kr_offset=2.,
                               anchors=[dict(frequency=20., order=6), dict(frequency=80., order=3)]))
    rows = {20.: dict(final_c=np.array([1., 2., 3.]), error=2.),
            80.: dict(final_c=np.array([4., 5., 6.]), error=1.)}
    return rows, None, None, None, None, cfg, None


def test_live_coordinates_distinguish_directions_and_restore_validation(workspace):
    saved = schedule_result()
    workspace.results[2] = saved
    workspace.job = True
    workspace.active_stage = 2
    workspace.live_origins = {'up': {}, 'down': {}, 'selected': {}}
    for direction, coordinate in [('up', [1., 2., 3.]), ('down', [4., 5., 6.])]:
        workspace.processing_result(dict(kind='origin_candidate', direction=direction,
                                         frequency=80., coordinate_mm=coordinate))
    figure = workspace.original_results.fig
    workspace.processing_result(dict(kind='origin_selected', frequency=80.,
                                     coordinate_mm=[1., 2., 3.], error=2., press_pct=3., order=3))
    assert workspace.original_results.fig is figure
    assert workspace.results[2] is saved
    for index, lines in enumerate(workspace.original_results._live_origin_lines):
        assert len({line.get_color() for line in lines.values()}) == 3
        np.testing.assert_array_equal(lines['selected'].get_ydata(), [index+1.])
        np.testing.assert_array_equal(lines['down'].get_ydata(), [index+4.])
    assert workspace.last_plot_error is None
    workspace.finished(dict(ok=False))
    assert workspace.live_origins is None
    assert workspace.last_plot_error is None
    assert workspace.original_results.fig is not figure
    assert not any('→' in line.get_label() for line in workspace.original_results.fig.axes[0].lines)


def test_harmonic_degree_plot_shows_saved_lf_and_stage4_preview(workspace):
    workspace.results[2] = schedule_result()
    workspace.update_selectors()
    workspace.view.setCurrentText('Harmonic Degree vs Frequency')
    assert workspace.last_plot_error is None
    ax = workspace.original_results.fig.axes[0]
    assert ax.get_title() == 'Harmonic Degree vs Frequency'
    assert ax.get_xscale() == 'log'
    np.testing.assert_array_equal(ax.lines[0].get_ydata()[:3], [6, 5, 3])
    assert ax.lines[0].get_ydata()[-1] == 7
    assert ax.lines[2].get_ydata()[-1] == 8
    assert 'may move' in workspace.original_results.fig._supxlabel.get_text()
    workspace.set_value(4, 'target_n_max', 10)
    workspace.draw()
    assert workspace.original_results.fig.axes[0].lines[2].get_ydata()[-1] == 9


def test_harmonic_degree_plot_handles_older_caches_without_schedule(workspace):
    workspace.results[2] = ({}, None, None, None, None, {}, None)
    view = draw_harmonic_degree(None, workspace)
    assert 'Rerun Stage 2' in view.fig.axes[0].texts[0].get_text()


def test_harmonic_degree_plot_marks_provisional_results(workspace):
    workspace.results[2] = schedule_result()
    anchor = workspace.results[2][5]['press_plan']['anchors'][0]
    anchor['candidates'] = [dict(order=anchor['order'], adequate=False)]
    view = draw_harmonic_degree(None, workspace)
    assert 'Provisional / threshold warning' in view.fig.axes[0].collections[0].get_label()
    assert '1 tested frequencies have provisional results' in view.fig._supxlabel.get_text()
