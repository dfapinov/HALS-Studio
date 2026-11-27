"""Resolve per-user settings and cache directories for each supported platform."""
import os
import sys
from pathlib import Path


def _windows_or_fallback_directory(name):
    root = Path(os.environ.get('LOCALAPPDATA', Path.home()))
    return root / 'HALS Studio' / name


def settings_directory():
    if sys.platform == 'darwin':
        return Path.home() / 'Library' / 'Application Support' / 'HALS Studio' / 'settings'
    return _windows_or_fallback_directory('settings')


def cache_directory():
    if sys.platform == 'darwin':
        return Path.home() / 'Library' / 'Caches' / 'HALS Studio' / 'cache'
    return _windows_or_fallback_directory('cache')