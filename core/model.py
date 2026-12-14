import json
import time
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


def read_events(response, on_done=None):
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
            if on_done is not None:
                on_done(item)
            yield 'done', item.get('done_reason', 'stop')
            return
    raise ModelError('Ollama stream ended without a completion event.')


class OllamaClient:
    def __init__(self):
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def stream(self, model, messages, tools=None, *, think=None, num_predict=2048):
        payload = {'model': model, 'messages': messages, 'stream': True,
                   'keep_alive': '10m' if model.split(':')[0] == 'gpt-oss' else '2m', 'options': {'num_ctx': 4096, 'num_predict': num_predict}}
        if think is not None:
            payload['think'] = think
        if tools:
            payload['tools'] = tools
        req = urllib.request.Request('http://127.0.0.1:11434/api/chat',
            data=json.dumps(payload).encode(), headers={'Content-Type': 'application/json'})
        started = time.monotonic()
        first_text = None
        def record(item):
            # No messages, tokens of text, URLs or conversation IDs are logged.
            try:
                metrics = {'model': model, 'think': think, 'tools': bool(tools),
                           'wall_s': round(time.monotonic()-started,3),
                           'first_text_s': round(first_text-started,3) if first_text is not None else None,
                           'done_reason': item.get('done_reason')}
                for key in ('total_duration','load_duration','prompt_eval_duration','eval_duration'):
                    if isinstance(item.get(key), (int,float)):
                        metrics[key.replace('_duration','_s')] = round(item[key]/1e9,3)
                for key in ('prompt_eval_count','eval_count'):
                    if isinstance(item.get(key),int): metrics[key]=item[key]
                path=ROOT/'runtime'/'performance.jsonl'
                path.parent.mkdir(parents=True,exist_ok=True)
                with path.open('a',encoding='utf-8') as f: f.write(json.dumps(metrics)+'\n')
            except OSError:
                pass  # Timing must never break a completed answer.
        try:
            with self.opener.open(req, timeout=180) as response:
                for kind,value in read_events(response, record):
                    if kind=='text' and first_text is None: first_text=time.monotonic()
                    yield kind,value
        except (OSError, ValueError, urllib.error.URLError) as exc:
            raise ModelError(f'Ollama request failed: {exc}') from exc
