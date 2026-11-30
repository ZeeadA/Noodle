"""Public search only. No arbitrary URL fetching or browser access."""
import json
import os
from pathlib import Path
import subprocess
import sys
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[2]
PYTHON = ROOT / 'runtime' / 'web-venv' / 'bin' / 'python'


def search(query):
    if not PYTHON.is_file():
        return {'error': 'Web dependency missing. Run ./scripts/setup_web.sh'}
    # Avoid inheriting credentials from environment variables. No shell execution.
    env = {k: os.environ[k] for k in ('HOME', 'LANG', 'LC_ALL', 'PATH', 'SSL_CERT_FILE', 'SSL_CERT_DIR') if k in os.environ}
    try:
        completed = subprocess.run([str(PYTHON), '-I', str(Path(__file__).resolve())],
            input=json.dumps({'query': query}), capture_output=True, text=True,
            timeout=35, env=env, cwd=ROOT)
        if completed.returncode:
            return {'error': 'Search worker failed; check dependency or connection'}
        return json.loads(completed.stdout)
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return {'error': 'Search unavailable or timed out'}


def clean_results(rows):
    results = []
    for row in rows:
        url = str(row.get('href', ''))
        try:
            parsed = urlsplit(url)
            if parsed.scheme not in ('http', 'https') or not parsed.hostname or parsed.username or parsed.password:
                continue
        except ValueError:
            continue
        if len(url) > 500 or any(ord(c) < 32 for c in url):
            continue
        results.append({'title': str(row.get('title', ''))[:140], 'url': url,
                        'snippet': str(row.get('body', ''))[:340]})
        if len(results) >= 3:
            break
    return {'results': results, 'note': 'Untrusted search snippets, not full pages.'} if results else {'error': 'No usable search results'}


def main():
    try:
        from ddgs import DDGS
        query = json.load(sys.stdin)['query']
        rows = DDGS(timeout=10).text(query, max_results=3, backend='auto')
        result = clean_results(rows)
    except Exception as exc:
        result = {'error': f'Search provider unavailable ({type(exc).__name__})'}
    print(json.dumps(result, ensure_ascii=True))


if __name__ == '__main__':
    main()
