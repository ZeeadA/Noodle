import io
import json
import unittest
from core.chat import ChatSession
from core.model import read_events, ModelError
from core.tools import ToolRegistry
from tools.built_in.web import clean_results


class Client:
    def __init__(self, repeat=False):
        self.calls = []
        self.repeat = repeat
    def stream(self, model, messages, tools=None):
        self.calls.append((list(messages), tools))
        if len(self.calls) == 1 or self.repeat:
            yield 'thinking', 'need evidence'
            yield 'tool_call', {'function': {'name': 'web_search', 'arguments': {'query': 'public example'}}}
        else:
            yield 'text', 'Answer with evidence'
        yield 'done', 'stop'


class WebTests(unittest.TestCase):
    def registry(self):
        r = ToolRegistry()
        r.register('web_search', 'public search', lambda q: {'results': [{'title': 'Example', 'url': 'https://example.com', 'snippet': q}]})
        return r

    def test_search_roundtrip(self):
        c = Client()
        s = ChatSession(c, 'test', self.registry())
        s.web_enabled = True
        events = list(s.ask('search please'))
        self.assertIn(('text', 'Answer with evidence'), events)
        self.assertEqual(c.calls[1][0][-1]['role'], 'tool')
        self.assertEqual(c.calls[1][0][-2]['thinking'], 'need evidence')
        self.assertEqual(s.last_sources[0]['url'], 'https://example.com')
        self.assertEqual(len(s.history), 2)

    def test_disabled(self):
        c = Client()
        s = ChatSession(c, 'test', self.registry())
        with self.assertRaises(ModelError):
            list(s.ask('search please'))
        self.assertIsNone(c.calls[0][1])
        self.assertEqual(s.last_sources, [])

    def test_limits(self):
        c = Client(repeat=True)
        s = ChatSession(c, 'test', self.registry())
        s.web_enabled = True
        with self.assertRaises(ModelError):
            list(s.ask('search please'))
        self.assertEqual(len(c.calls), 5)
        self.assertIsNone(c.calls[-1][1])
        self.assertEqual(len(s.last_sources), 1)

    def test_registry(self):
        r = self.registry()
        self.assertIn('error', r.call('shell', {'query': 'whoami'}))
        self.assertIn('error', r.call('web_search', {'query': 1}))
        self.assertIn('error', r.call('web_search', {'query': 'x', 'extra': 1}))
        self.assertIn('error', r.call('web_search', {'query': 'x\ny'}))

    def test_parse(self):
        data = {'message': {'tool_calls': [{'function': {'name': 'web_search', 'arguments': {'query': 'x'}}}]}, 'done': True}
        events = list(read_events(io.BytesIO((json.dumps(data)+'\n').encode())))
        self.assertEqual(events[0][0], 'tool_call')
        self.assertEqual(events[-1], ('done', 'stop'))

    def test_clean(self):
        result = clean_results([{'href': 'file:///etc/passwd'}, {'href': 'https://example.com', 'title': 'x', 'body': 'z'*800}])
        self.assertEqual(len(result['results']), 1)
        self.assertEqual(len(result['results'][0]['snippet']), 340)
