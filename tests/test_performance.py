import io,json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from core.chat import ChatSession,is_quick_chat
from core.model import OllamaClient

class PerformanceTests(unittest.TestCase):
    def test_greetings_are_narrow(self):
        self.assertTrue(is_quick_chat(' Hi! '))
        for text in ('hi, search the web','What is today?', 'Write code', 'thanks, now debug this'):
            self.assertFalse(is_quick_chat(text))
    def test_low_effort_and_auto_web_retained(self):
        c=OllamaClient()
        with patch.object(c,'stream',return_value=iter([('text','Hello'),('done','stop')])) as stream:
            s=ChatSession(c,'gpt-oss:20b'); s.web_enabled=True
            self.assertIn(('text','Hello'),list(s.ask('hi')))
            self.assertEqual(stream.call_args.kwargs['think'],'low')
            self.assertNotIn('tools',stream.call_args.kwargs)
            self.assertTrue(s.web_enabled)
        with patch.object(c,'stream',return_value=iter([('text','Answer'),('done','stop')])) as stream:
            list(s.ask('Explain how to debug this program.'))
            self.assertEqual(len(stream.call_args.kwargs['tools']),2)
            self.assertNotIn('think',stream.call_args.kwargs)
    def test_payload_and_private_metrics(self):
        c=OllamaClient()
        raw=b'{"message":{"content":"hello"}}\n{"done":true,"done_reason":"stop","load_duration":1000000000,"eval_count":5}\n'
        with tempfile.TemporaryDirectory() as d, patch('core.model.ROOT',Path(d)), patch.object(c.opener,'open',return_value=io.BytesIO(raw)) as call:
            events=list(c.stream('gpt-oss:20b',[{'role':'user','content':'PRIVATE_TEST'}],think='low'))
            payload=json.loads(call.call_args.args[0].data)
            self.assertEqual(payload['keep_alive'],'10m')
            self.assertEqual(payload['think'],'low')
            text=(Path(d)/'runtime/performance.jsonl').read_text()
            self.assertNotIn('PRIVATE_TEST',text)
            self.assertNotIn('hello',text)
            self.assertEqual(json.loads(text)['load_s'],1.0)
            self.assertEqual(events[-1],('done','stop'))
