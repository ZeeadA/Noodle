import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from core.chat import ChatSession, load_web_mode, save_web_mode, WEB_POLICY
from core.tools import ToolRegistry
from tools.built_in.page import target, public_address, extract, read_page

class ResearchTests(unittest.TestCase):
    def test_settings(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/'mode.txt'
            self.assertTrue(load_web_mode(p))
            save_web_mode(False,p)
            self.assertFalse(load_web_mode(p))
            save_web_mode(True,p)
            self.assertTrue(load_web_mode(p))
    def test_url_blocks(self):
        for url in ('file:///etc/passwd','http://user:pass@example.com','http://example.com:1234','http://example.com/\nfoo','http://example.com\\@localhost'):
            with self.assertRaises(ValueError): target(url)
    def test_dns_blocks(self):
        for ip in ('127.0.0.1','192.168.1.1','169.254.169.254','::1','100.64.0.1','224.0.0.1'):
            with patch('socket.getaddrinfo',return_value=[(0,0,0,'',(ip,80))]):
                with self.assertRaises(ValueError): public_address('test',80)
        with patch('socket.getaddrinfo',return_value=[(0,0,0,'',('8.8.8.8',80))]):
            self.assertEqual(public_address('test',80),'8.8.8.8')
    def test_extract(self):
        title, text = extract('<title>Test</title><script>bad</script><p>Good text</p><style>bad</style>','text/html')
        self.assertEqual((title,text),('Test','Good text'))
    def test_auto_no_search(self):
        class Client:
            def stream(self, model, messages, tools=None):
                self.tools = tools
                yield 'text','Hello'
                yield 'done','stop'
        client = Client()
        session = ChatSession(client,'test')
        session.web_enabled = True
        self.assertIn(('text','Hello'),list(session.ask('Hi')))
        self.assertIsNone(client.tools)
        self.assertTrue(session.web_enabled)
        self.assertEqual(session.last_sources,[])
    def test_read_roundtrip(self):
        class Client:
            count = 0
            def stream(self, model, messages, tools=None):
                self.count += 1
                if self.count == 1:
                    yield 'tool_call', {'function':{'name':'web_read','arguments':{'query':'https://example.com'}}}
                else:
                    yield 'text','Evidence'
                yield 'done','stop'
        registry = ToolRegistry()
        registry.register('web_read','Read',lambda url:{'results':[{'title':'Example','url':url,'kind':'page','text':'Evidence'}]})
        session = ChatSession(Client(),'test',registry)
        session.web_enabled = True
        self.assertIn(('text','Evidence'),list(session.ask('Read this')))
        self.assertEqual(session.last_sources[0]['kind'],'page')
