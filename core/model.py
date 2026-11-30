import json
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class ModelError(RuntimeError):
    pass


def load_models(path=ROOT / 'models' / 'manifest.tsv'):
    models = {}
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        role, model, *_ = line.split()
        if role in models:
            raise ValueError(f'Duplicate model role: {role}')
        models[role] = model
    return models


def read_events(response):
    """Translate Ollama stream into UI-independent events."""
    for line in response:
        if not line.strip():
            continue
        item = json.loads(line)
        if item.get('error'):
            raise ModelError(str(item['error']))
        msg = item.get('message', {})
        if msg.get('thinking'):
            yield 'thinking', msg['thinking']
        if msg.get('content'):
            yield 'text', msg['content']
        for call in msg.get('tool_calls') or []:
            yield 'tool_call', call
        if item.get('done'):
            yield 'done', item.get('done_reason', 'stop')
            return
    raise ModelError('Ollama stream ended without a completion event.')


class OllamaClient:
    def __init__(self):
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def stream(self, model, messages, tools=None, *, think=None, num_predict=2048):
        payload = {'model': model, 'messages': messages, 'stream': True,
                   'keep_alive': '2m', 'options': {'num_ctx': 4096, 'num_predict': num_predict}}
        if think is not None:
            payload['think'] = think
        if tools:
            payload['tools'] = tools
        req = urllib.request.Request('http://127.0.0.1:11434/api/chat',
            data=json.dumps(payload).encode(), headers={'Content-Type': 'application/json'})
        try:
            with self.opener.open(req, timeout=180) as response:
                yield from read_events(response)
        except (OSError, ValueError, urllib.error.URLError) as exc:
            raise ModelError(f'Ollama request failed: {exc}') from exc
