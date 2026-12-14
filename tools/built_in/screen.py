"""On-demand, local-only KDE screenshot acquisition. Never records continuously."""
import base64
import io
import shutil
import subprocess
import tempfile
from pathlib import Path


def capture_screen(cancelled=lambda: False, *, active=False):
    if cancelled():
        raise InterruptedError('Capture cancelled.')
    binary = shutil.which('spectacle')
    if not binary:
        raise RuntimeError('KDE Spectacle is missing. Install it with sudo dnf install spectacle.')
    with tempfile.TemporaryDirectory(prefix='noodle-screen-') as tmp:
        path = Path(tmp) / 'screen.png'
        result = subprocess.run([binary, '-b', '-n', '-a' if active else '-f', '-o', str(path)],
                                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.PIPE, timeout=20, check=False)
        if cancelled():
            raise InterruptedError('Capture cancelled.')
        if result.returncode or not path.is_file():
            raise RuntimeError('Spectacle did not produce a screenshot. Check KDE capture permissions and your unlocked desktop.')
        if path.stat().st_size > 32 * 1024 * 1024:
            raise ValueError('Screenshot exceeds the 32 MiB capture limit.')
        from PIL import Image
        with Image.open(path) as im:
            if im.width * im.height > 24_000_000:
                raise ValueError('Screenshot exceeds the 24 megapixel capture limit.')
            original = im.size
            im = im.convert('RGB')
            im.thumbnail((2048, 2048))
            out = io.BytesIO()
            im.save(out, format='PNG')
            return base64.b64encode(out.getvalue()).decode('ascii'), original, im.size
