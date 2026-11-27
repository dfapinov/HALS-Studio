from pathlib import Path

from hals_studio import user_paths


def test_macos_settings_and_cache_use_native_user_directories(monkeypatch, tmp_path):
    monkeypatch.setattr(user_paths.sys, 'platform', 'darwin')
    monkeypatch.setattr(Path, 'home', lambda: tmp_path)
    monkeypatch.setenv('LOCALAPPDATA', str(tmp_path / 'windows'))

    assert user_paths.settings_directory() == (
        tmp_path / 'Library' / 'Application Support' / 'HALS Studio' / 'settings'
    )
    assert user_paths.cache_directory() == tmp_path / 'Library' / 'Caches' / 'HALS Studio' / 'cache'


def test_windows_settings_and_cache_keep_localappdata_layout(monkeypatch, tmp_path):
    local_app_data = tmp_path / 'AppData' / 'Local'
    monkeypatch.setattr(user_paths.sys, 'platform', 'win32')
    monkeypatch.setattr(Path, 'home', lambda: tmp_path)
    monkeypatch.setenv('LOCALAPPDATA', str(local_app_data))

    assert user_paths.settings_directory() == local_app_data / 'HALS Studio' / 'settings'
    assert user_paths.cache_directory() == local_app_data / 'HALS Studio' / 'cache'


def test_non_windows_fallback_keeps_home_directory_layout(monkeypatch, tmp_path):
    monkeypatch.setattr(user_paths.sys, 'platform', 'linux')
    monkeypatch.setattr(Path, 'home', lambda: tmp_path)
    monkeypatch.delenv('LOCALAPPDATA', raising=False)

    assert user_paths.settings_directory() == tmp_path / 'HALS Studio' / 'settings'
    assert user_paths.cache_directory() == tmp_path / 'HALS Studio' / 'cache'