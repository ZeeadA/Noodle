import io
import tempfile
import unittest
from pathlib import Path
from core.model import load_models, read_events, ModelError
from core.chat import ChatSession


class FakeClient:
    def stream(self, model, messages):
        self.messages = messages
        yield 'thinking', 'example reasoning'
        yield 'text', 'Hello'
        yield 'done', 'stop'


class CoreTests(unittest.TestCase):
    def test_manifest(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'manifest.tsv'
            p.write_text('reasoning gpt-oss:20b abc\nvision mimo-v2.6:9b def\n')
            self.assertEqual(load_models(p)['reasoning'], 'gpt-oss:20b')

    def test_stream(self):
        data = b'{"message":{"thinking":"x"}}\n{"message":{"content":"Hi"}}\n{"done":true}\n'
        self.assertEqual(list(read_events(io.BytesIO(data))), [('thinking', 'x'), ('text', 'Hi'), ('done', 'stop')])

    def test_interrupted_stream(self):
        with self.assertRaises(ModelError):
            list(read_events(io.BytesIO(b'{"message":{"content":"Hi"}}\n')))

    def test_history_and_reset(self):
        client = FakeClient()
        session = ChatSession(client, 'test')
        list(session.ask('first'))
        list(session.ask('second'))
        self.assertEqual(client.messages[1]['content'], 'first')
        self.assertEqual(len(session.history), 4)
        self.assertEqual(session.last_thinking, "example reasoning")
        self.assertNotIn("thinking", session.history[-1])
        session.reset()
        self.assertEqual(session.history, [])
        self.assertEqual(session.last_thinking, "")

    def test_incomplete_not_saved(self):
        class Incomplete:
            def stream(self, model, messages):
                yield 'text', 'partial'
                yield 'done', 'length'
        session = ChatSession(Incomplete(), 'test')
        list(session.ask('first'))
        self.assertEqual(session.history, [])


if __name__ == '__main__':
    unittest.main()
