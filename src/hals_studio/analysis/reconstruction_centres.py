"""Observation-sphere centres from project waypoints, in measurement coordinates."""
import numpy as np


def reconstruction_centres(grid):
    centres = [('Scanner Origin (0, 0, 0)', [0., 0., 0.])]
    def add(name, values):
        try:
            r, phi, z = map(float, values)
        except (TypeError, ValueError):
            return
        if not np.isfinite([r, phi, z]).all() or r < 0:
            return
        phi = np.deg2rad(phi)
        centres.append((name, [r*np.cos(phi)/1000, r*np.sin(phi)/1000, z/1000]))
    for name, prefix in [('Tweeter', 'tw'), ('Reference Origin', 'ref_origin')]:
        add(name, [grid.get(f'wp_{prefix}_{axis}') for axis in ('r', 'phi', 'z')])
    for point in grid.get('user_positions', []):
        add(point.get('name') or 'Additional point', [point.get(axis) for axis in ('r', 'phi', 'z')])
    return centres


def measurement_sphere(source):
    """Read the enclosing measurement sphere from an open coefficient file."""
    import json
    if 'grid_radius_m' in source and 'grid_centre_m' in source:
        return np.asarray(source['grid_centre_m'][()]), float(source['grid_radius_m'][()])
    if 'press_plan_json' in source:
        plan = json.loads(source['press_plan_json'][()])
        if 'centre_m' in plan and 'radius_m' in plan:
            return np.asarray(plan['centre_m']), float(plan['radius_m'])
    return None
