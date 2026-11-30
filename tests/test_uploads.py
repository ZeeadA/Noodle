import tempfile
import unittest
from pathlib import Path
from core.attachments import pack,unpack,display_prompt,read_selected,tidy_title
from core.memory import MemoryStore
from core.chat import ChatSession
from interface.math_render import formulas,render_png

class UploadTests(unittest.TestCase):
    def test_storage_and_deletion(self):
        with tempfile.TemporaryDirectory() as d:
            m=MemoryStore(Path(d)/'db.sqlite')
            try:
                p=pack('Explain',[{'name':'a.txt','excerpt':'private alpha'}]); m.append(p,'response')
                self.assertTrue(m.has_attachments()); self.assertNotIn('private alpha',display_prompt(p)); self.assertEqual(unpack(p)[1][0]['excerpt'],'private alpha')
                cid=m.active_id; m.select_chat(m.new_chat()); self.assertFalse(m.has_attachments()); m.delete_chat(cid)
                self.assertEqual(m.db.execute('SELECT count(*) FROM chat_exchanges').fetchone()[0],0)
            finally: m.close()
    def test_upload_disables_tools(self):
        class Client:
            def stream(self,model,messages,tools=None):
                assert not tools
                yield 'text','ok'; yield 'done','stop'
        with tempfile.TemporaryDirectory() as d:
            m=MemoryStore(Path(d)/'db.sqlite')
            try:
                s=ChatSession(Client(),'test',memory=m); s.web_enabled=True
                list(s.ask(pack('Read',[{'name':'a.txt','excerpt':'alpha'}])))
                s=ChatSession(Client(),'test',memory=m); s.web_enabled=True; list(s.ask('follow up'))
                self.assertFalse(s.web_enabled)
            finally: m.close()
    def test_read_and_title(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'a.py'; p.write_text('print(1)'); self.assertEqual(read_selected(p),('a.py','text','print(1)'))
            p=Path(d)/'a.exe'; p.write_bytes(b'test'); self.assertRaises(ValueError,read_selected,p)
        self.assertEqual(tidy_title('  "A short title"  '),'A short title')
    def test_math(self):
        t,items=formulas(r'Answer: \(x^2\), `\(x\)` and \[\frac{1}{2}\]')
        self.assertEqual(len(items),2); self.assertIn(r'`\(x\)`',t)
        try: import matplotlib
        except ImportError: self.skipTest('matplotlib unavailable')
        self.assertTrue(render_png(r'\frac{1}{2}').startswith(b'\x89PNG'))
