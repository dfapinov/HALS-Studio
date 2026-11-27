"""Build a native macOS app bundle and drag-to-Applications disk image."""
import argparse
import os
import platform
import re
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
VERSION_PATTERN = re.compile(r'\d+\.\d+\.\d+(?:-[0-9A-Za-z][0-9A-Za-z.-]*)?')
ICONSET_FILES = (
    ('icon_16x16.png', 16),
    ('icon_16x16@2x.png', 32),
    ('icon_32x32.png', 32),
    ('icon_32x32@2x.png', 64),
    ('icon_128x128.png', 128),
    ('icon_128x128@2x.png', 256),
    ('icon_256x256.png', 256),
    ('icon_256x256@2x.png', 512),
    ('icon_512x512.png', 512),
    ('icon_512x512@2x.png', 1024),
)


def _architecture_name():
    architecture = platform.machine().lower()
    if architecture in ('arm64', 'aarch64'):
        return 'arm64'
    if architecture == 'x86_64':
        return 'x86_64'
    raise RuntimeError(f'Unsupported macOS architecture: {architecture}')


def _create_icon():
    build_dir = ROOT / 'build' / 'macos'
    iconset = build_dir / 'studio.iconset'
    icon_path = build_dir / 'studio.icns'
    if iconset.exists():
        shutil.rmtree(iconset)
    iconset.mkdir(parents=True)
    with Image.open(ROOT / 'src' / 'hals_studio' / 'resources' / 'studio.ico') as source:
        source_image = source.convert('RGBA')
        for filename, size in ICONSET_FILES:
            source_image.resize((size, size), Image.Resampling.LANCZOS).save(iconset / filename)
    subprocess.run(['iconutil', '-c', 'icns', '-o', str(icon_path), str(iconset)], check=True)
    return icon_path


def build(version, output_dir):
    if sys.platform != 'darwin':
        raise RuntimeError('The macOS application must be built on a native macOS runner.')
    if not VERSION_PATTERN.fullmatch(version):
        raise ValueError('Use a version such as 0.1.0 or 0.1.0-rc.1.')

    architecture = _architecture_name()
    _create_icon()
    dist_dir = ROOT / 'dist' / 'macos'
    work_dir = ROOT / 'build' / 'macos' / 'pyinstaller'
    environment = os.environ.copy()
    environment['PYTHONPATH'] = str(ROOT / 'src')
    subprocess.run([
        sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean',
        '--distpath', str(dist_dir), '--workpath', str(work_dir),
        str(ROOT / 'studio_macos.spec'),
    ], cwd=ROOT, env=environment, check=True)

    app_bundle = dist_dir / 'HALS Studio.app'
    if not app_bundle.is_dir():
        raise FileNotFoundError(f'PyInstaller did not create the expected app bundle: {app_bundle}')

    output_dir = Path(output_dir)
    if not output_dir.is_absolute():
        output_dir = ROOT / output_dir
    output_dir.mkdir(parents=True, exist_ok=True)
    staging_dir = ROOT / 'build' / 'macos' / 'dmg-root'
    if staging_dir.exists():
        shutil.rmtree(staging_dir)
    staging_dir.mkdir(parents=True)
    shutil.copytree(app_bundle, staging_dir / app_bundle.name, symlinks=True)
    (staging_dir / 'Applications').symlink_to('/Applications', target_is_directory=True)

    image_path = output_dir / f'HALS-Studio-macOS-{architecture}-{version}.dmg'
    subprocess.run([
        'hdiutil', 'create', '-volname', 'HALS Studio', '-srcfolder', str(staging_dir),
        '-ov', '-format', 'UDZO', str(image_path),
    ], check=True)
    return image_path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--version', required=True, help='Release or test build version')
    parser.add_argument('--output-dir', default='installer', help='Directory for the generated DMG')
    args = parser.parse_args()
    print(build(args.version, args.output_dir))


if __name__ == '__main__':
    main()