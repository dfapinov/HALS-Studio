"""Relative coefficient power by spherical harmonic degree and source field."""
from functools import lru_cache
from pathlib import Path

import numpy as np


SPHERE_RADIUS_M = 1.0
SPHERE_DIRECTIONS = 256
SAMPLES_PER_OCTAVE = 24


class PowerLegend:
    """Clickable checkbox labels; visibility never changes the calculated total."""
    def __init__(self, fig, hidden):
        from matplotlib.legend_handler import HandlerBase
        from matplotlib.lines import Line2D
        from matplotlib.patches import FancyBboxPatch
        from hals_studio.ui.viewer_theme import colour

        boxes = {}
        class CheckboxHandle(HandlerBase):
            def create_artists(self, legend, original, xd, yd, width, height, fontsize, transform):
                size = fontsize*.8
                box = FancyBboxPatch((-xd, (height-size)/2-yd), size, size,
                                     boxstyle='round,pad=0,rounding_size=1',
                                     linewidth=.8, transform=transform)
                stroke = Line2D([size+4-xd, width-xd], [height/2-yd]*2)
                self.update_prop(stroke, original, legend)
                stroke.set_transform(transform)
                boxes[original] = box
                return [stroke, box]

        self.fig = fig
        self.hidden = hidden
        self.lines = list(fig.axes[0].lines)
        label_colour = fig.axes[0].get_legend().texts[0].get_color()
        self.legend = fig.axes[0].legend(handles=self.lines, loc='lower left',
            bbox_to_anchor=(0, 1.07, 1, .1), mode='expand',
            ncol=min(7, len(self.lines)), fontsize=8, frameon=False,
            handlelength=3.5, handler_map={line: CheckboxHandle() for line in self.lines})
        self.boxes = [boxes[line] for line in self.lines]
        self.selected_colour = '#599bda'
        self.border_colour = colour('#91e5f1')
        self.empty_colour = colour('#466074')
        self.legend.set_draggable(False)
        self.artists = {}
        for i, (text, handle) in enumerate(zip(self.legend.texts, self.legend.legend_handles)):
            text.set_color(label_colour)
            text.set_picker(True); handle.set_picker(6)
            self.artists[text] = self.artists[handle] = i
            self.boxes[i].set_picker(True)
            self.artists[self.boxes[i]] = i
        self.refresh()
        self.connection = fig.canvas.mpl_connect('pick_event', self.pick)

    def refresh(self):
        for i, (line, text, handle) in enumerate(zip(self.lines, self.legend.texts, self.legend.legend_handles)):
            visible = i not in self.hidden
            line.set_visible(visible)
            text.set_text(line.get_label())
            self.boxes[i].set_facecolor(self.selected_colour if visible else 'none')
            self.boxes[i].set_edgecolor(self.border_colour if visible else self.empty_colour)
            text.set_alpha(1. if visible else .45)
            handle.set_alpha(1. if visible else .25)

    def pick(self, event):
        if event.artist not in self.artists or event.mouseevent.button != 1:
            return
        index = self.artists[event.artist]
        if event.mouseevent.key == 'shift':
            self.hidden.clear()
            self.hidden.update(i for i in range(len(self.lines)) if i != index)
        elif index in self.hidden:
            self.hidden.remove(index)
        else:
            self.hidden.add(index)
        self.refresh()
        self.fig.canvas.draw_idle()


def degree_power(freqs, coeffs, orders, speed=343.0, *, field='Internal field'):
    """Return relative power, summed over m, for C or D coefficients.

    Orthonormal Y_nm and h_n^(2)(kr) give integral |p|² r² dΩ =
    sum |C_nm|² / k². The common acoustic impedance and absolute pressure
    calibration are omitted: saved coefficients use the measurement scale.
    Apply the same 1/k² scaling to external D coefficients for comparison,
    consistent with the C/D coefficient-power ratio used in Stage 3.
    External modal power is not net radiated power: the regular j_n field
    contains both incoming and outgoing components.
    Degrees not included in a frequency's solve are zero, not padded modes.
    """
    freqs = np.asarray(freqs, float)
    orders = np.asarray(orders, int)
    if not np.isfinite(speed) or speed <= 0:
        raise ValueError('Speed of sound must be positive and finite.')
    if field not in ('Internal field', 'External field'):
        raise ValueError('Unknown sound power field.')
    power = np.zeros((len(freqs), int(orders.max()) + 1))
    for i, (freq, order) in enumerate(zip(freqs, orders)):
        if not np.isfinite(freq) or freq <= 0:
            power[i] = np.nan
            continue
        count = (order+1)**2
        row = np.asarray(coeffs[i])[:2*count]
        outgoing, external = row[::2], row[1::2]
        selected = outgoing if field == 'Internal field' else external
        if len(row) != 2*count or not np.isfinite(selected).all():
            power[i] = np.nan
            continue
        k = 2*np.pi*freq/speed
        modes = np.abs(selected)**2 / k**2
        for degree in range(order+1):
            power[i, degree] = modes[degree**2:(degree+1)**2].sum()
    return power


@lru_cache(maxsize=2)
def _sphere_pressure(path, modified_ns, size):
    """Spatial mean-square pressure by degree and coherent total for both fields."""
    from hals_studio.process_engine.harmonic_basis import build_field_matrix
    from hals_studio.process_engine.stage3_spl_change import evaluation_sphere
    from hals_studio.process_engine.stage3_optimize_she_settings import select_stage3_frequency_indices
    from hals_studio.process_engine.utils import load_she_h5, translate_coordinates

    data = load_she_h5(path)
    freqs = data['freqs']
    indices = select_stage3_frequency_indices(freqs, freqs.min(), freqs.max(), SAMPLES_PER_OCTAVE)
    orders = data['N_used'][indices]
    max_order = int(max(orders))
    sphere = evaluation_sphere(SPHERE_DIRECTIONS, SPHERE_RADIUS_M)
    speed = data.get('speed_of_sound_mps') or 343.
    origins = data.get('origins_mm')
    fixed = data.get('room_origin_mm')
    energy = np.full((2, len(indices), max_order+1), np.nan)
    total = np.empty((2, len(indices)))
    for row, (index, order) in enumerate(zip(indices, orders)):
        outgoing = np.zeros(3) if origins is None else origins[index]/1000.
        room = outgoing if fixed is None else fixed/1000.
        k = 2*np.pi*freqs[index]/speed
        for field, (name, origin) in enumerate((('internal', outgoing), ('external', room))):
            coords = translate_coordinates(*sphere, origin)
            matrix, actual = build_field_matrix(coords, order, k, name)
            if actual != order:
                raise ValueError('Nonfinite field basis on the 1 m pressure sphere.')
            weights = data['coeffs'][index, field:2*(order+1)**2:2]
            # Each n block contains 2n+1 consecutive m coefficients.
            by_degree = np.add.reduceat(matrix*weights, np.arange(order+1)**2, axis=1)
            energy[field, row, :order+1] = np.mean(abs(by_degree)**2, axis=0)
            total[field, row] = np.mean(abs(by_degree.sum(axis=1))**2)
    return freqs[indices], energy, total


def sound_power_figure(path, field='Internal field', *, pressure=False):
    from hals_studio.process_engine.utils import load_she_h5
    from matplotlib.figure import Figure
    from matplotlib.ticker import FuncFormatter
    from hals_studio.ui.plotting.plots import audio_frequency, audio_ticks
    from hals_studio.ui.viewer_theme import colour

    if pressure:
        path = Path(path).resolve()
        stat = path.stat()
        freqs, energies, totals = _sphere_pressure(path, stat.st_mtime_ns, stat.st_size)
        index = ('Internal field', 'External field').index(field)
        power, total = energies[index], totals[index]
        reference = np.concatenate((energies.ravel(), totals.ravel()))
    else:
        data = load_she_h5(path)
        freqs = np.asarray(data['freqs'])
        speed = data.get('speed_of_sound_mps')
        speed = 343.0 if speed is None else float(speed)
        internal_power = degree_power(freqs, data['coeffs'], data['N_used'], speed,
                                      field='Internal field')
        power = (internal_power if field == 'Internal field' else
                 degree_power(freqs, data['coeffs'], data['N_used'], speed, field=field))
        valid = np.isfinite(freqs) & (freqs > 0)
        freqs, power = freqs[valid], power[valid]
        if not len(freqs):
            raise ValueError('No positive frequencies available for sound power.')
        total = power.sum(axis=1)
        reference = internal_power[valid].sum(axis=1)
    def levels(values):
        with np.errstate(divide='ignore', invalid='ignore'):
            return np.where(values > 0, 10*np.log10(values), np.nan)
    fig = Figure(figsize=(12, 7), layout='constrained')
    ax = fig.subplots()
    ax.semilogx(freqs, levels(total), color=colour('#47d7ec'),
                linewidth=2.8, label='Total field pressure' if pressure else 'Total sound power' if field=='Internal field' else 'Total modal power', zorder=10)
    palette = ['#ffba68', '#baacf8', '#7ae2b1', '#fa7b95', '#f3e69b',
               '#80baff', '#df9dd3', '#aec7d4']
    for degree in range(power.shape[1]):
        ax.plot(freqs, levels(power[:, degree]), color=colour(palette[degree % len(palette)]),
                linestyle=['-', '--', '-.', ':'][(degree // len(palette)) % 4],
                linewidth=1.1, label=f'N={degree}')
    ax.set(title=f'Sound Power vs Harmonic Degree — {field}', xlabel='Frequency (Hz)',
           ylabel='Sound power (relative dB)' if field=='Internal field' else 'Modal power (relative dB)')
    if pressure:
        ax.set_ylabel("Spatial RMS pressure (relative dB)")
    # Keep both field views on the internal field's measurement-level range.
    total_levels = levels(reference)
    finite = total_levels[np.isfinite(total_levels)]
    if len(finite):
        top = 10*np.ceil((finite.max()+3)/10)
        ax.set_ylim(top-100, top)
    ax.set_xticks(audio_ticks(freqs.min(), freqs.max()))
    ax.xaxis.set_major_formatter(FuncFormatter(lambda value, pos: audio_frequency(value)))
    if freqs.max() > freqs.min(): ax.set_xlim(freqs.min(), freqs.max())
    ax.grid(True, which='major', alpha=.45)
    ax.grid(True, which='minor', alpha=.15)
    ax.legend(loc='lower left', bbox_to_anchor=(0, 1.07, 1, .1), mode='expand',
              ncol=min(7, power.shape[1]+1), fontsize=8, frameon=False)
    note = ('Outgoing coefficient power • Measurement level scale' if field=='Internal field' else
            'External coefficient power • Same scaling as internal • Measurement level scale')
    if pressure:
        note = (f"Sphere radius {SPHERE_RADIUS_M:g} m from measurement origin  |  "
                f"{SPHERE_DIRECTIONS} directions  |  1/{SAMPLES_PER_OCTAVE}-octave targets")
    fig.supxlabel(note, fontsize=8)
    return fig
