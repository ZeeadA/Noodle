import base64
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from core.attachments import MARK
from core.chat import ChatSession, explicit_launch, explicit_screen
from core.memory import MemoryStore
from tools.built_in.desktop import DesktopTools
from tools.built_in.screen import capture_screen


def call(name,query):
    return 'tool_call',{'function':{'name':name,'arguments':{'query':query}}}

class ScreenControlTests(unittest.TestCase):
    def test_direct_intents(self):
        for prompt in ('Open Firefox','Can you launch Dolphin','please go to YouTube'):
            self.assertTrue(explicit_launch(prompt))
        self.assertFalse(explicit_launch('How do I open Firefox?'))
        self.assertFalse(explicit_launch('Show me how to open Firefox'))
        for prompt in ('Look at my screen','Can you see my screen?','What is on my screen?','Take a screenshot'):
            self.assertTrue(explicit_screen(prompt))
        self.assertFalse(explicit_screen('How do screenshots work?'))
    def test_launch_confirmation_and_volume(self):
        approve=Mock(return_value=True)
        d=DesktopTools(approve,routine_allowed=lambda title:True)
        with patch.object(d,'launch',return_value={'status':'ok'}) as launch:
            d.open_url('https://example.com'); launch.assert_called_once(); approve.assert_not_called()
        with patch('tools.built_in.desktop.checked',side_effect=['Volume: 0.80','','Volume: 0.25']):
            d.volume('25'); approve.assert_called_once()
    def test_cancelled_launch(self):
        d=DesktopTools(Mock(),cancelled=lambda:True,routine_allowed=lambda title:True)
        with patch.object(d,'launch') as launch:
            self.assertIn('error',d.open_url('https://example.com')); launch.assert_not_called()
    def test_capture_requires_consent_and_is_bounded(self):
        screen=Mock(return_value={'status':'ok'}); approve=Mock(return_value=False)
        d=DesktopTools(approve,screen=screen)
        self.assertIn('error',d.inspect_screen('window')); screen.assert_not_called()
        d=DesktopTools(approve,screen=screen,screen_allowed=lambda:True)
        self.assertEqual(d.inspect_screen('window')['status'],'ok'); self.assertIn('error',d.inspect_screen('again')); screen.assert_called_once()
    def test_capture_tempfile_and_dimensions(self):
        from PIL import Image
        seen=[]
        def fake_run(args,**kw):
            path=Path(args[-1]); seen.append(path); Image.new('RGB',(2560,1440),'red').save(path)
            return Mock(returncode=0)
        with patch('tools.built_in.screen.shutil.which',return_value='/usr/bin/spectacle'),patch('tools.built_in.screen.subprocess.run',side_effect=fake_run):
            data,original,size=capture_screen()
        self.assertEqual(original,(2560,1440)); self.assertEqual(size,(2048,1152))
        self.assertFalse(seen[0].exists())
        with Image.open(io.BytesIO(base64.b64decode(data))) as im: self.assertEqual(im.size,size)
    def test_external_evidence_prevents_auto_launch(self):
        class Client:
            def __init__(self): self.n=0
            def stream(self,model,messages,tools=None):
                self.n+=1
                if self.n==1: yield call('web_search','example')
                elif self.n==2: yield call('desktop_open_url','https://example.com')
                else: yield 'text','done'
                yield 'done','stop'
        s=ChatSession(Client(),'test'); s.desktop_enabled=True; s.web_enabled=True
        approve=Mock(return_value=False)
        d=DesktopTools(approve,routine_allowed=s.routine_launch_allowed); d.register(s.registry)
        # Replace the web handler to ensure no actual network access during tests.
        s.registry._tools['web_search']=('search',Mock(return_value={'results':[]}))
        with patch.object(d,'launch') as launch:
            list(s.ask('Open example.com')); launch.assert_not_called(); approve.assert_called_once()
    def test_screen_result_blocks_web_same_batch_and_later(self):
        class Client:
            def __init__(self): self.n=0; self.schemas=[]; self.messages=[]
            def stream(self,model,messages,tools=None):
                self.n+=1; self.schemas.append(tools); self.messages.append(list(messages))
                if self.n==1:
                    yield call('desktop_inspect_screen','visible app')
                    yield call('web_search','private screen details')
                else: yield 'text','screen described'
                yield 'done','stop'
        with tempfile.TemporaryDirectory() as td:
            m=MemoryStore(Path(td)/'db.sqlite')
            try:
                c=Client(); s=ChatSession(c,'test',memory=m); s.desktop_enabled=True; s.web_enabled=True
                d=DesktopTools(lambda *a:True,screen=lambda q:{'observation':'private screen'},screen_allowed=s.screen_capture_allowed); d.register(s.registry)
                web=Mock(return_value={'results':[]}); s.registry._tools['web_search']=('search',web)
                list(s.ask('What is this window?'))
                web.assert_not_called(); self.assertTrue(m.has_attachments()); self.assertIn(MARK,s.last_prompt)
                self.assertTrue(all(t['function']['name'].startswith('desktop_') for t in c.schemas[1]))
                self.assertTrue(any('private screen' in x['content'] for x in c.messages[1] if x['role']=='tool'))
                s2=ChatSession(Client(),'test',memory=m); s2.web_enabled=True
                # No tools on a private chat when desktop tools are not enabled.
                s2.client.n=1; list(s2.ask('Follow up')); self.assertFalse(s2.web_enabled)
                self.assertIsNone(s2.client.schemas[0]); self.assertNotIn('private screen',m.transcript()[0][0])
            finally: m.close()

if __name__=='__main__': unittest.main()
