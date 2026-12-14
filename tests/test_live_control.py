import base64, io, unittest
from unittest.mock import Mock, patch
from PIL import Image
from core.chat import ChatSession, desktop_intent, mouse_intent
from tools.built_in.live import parse_action, stable_target, navigate
from tools.built_in.desktop import DesktopTools
from tools.built_in.screen import capture_screen
from pathlib import Path

def img(color):
    out=io.BytesIO(); Image.new('RGB',(640,360),color).save(out,format='PNG'); return base64.b64encode(out.getvalue()).decode()

class LiveTests(unittest.TestCase):
    def test_intent(self):
        for x in ('What does this say?', 'What is this window?', 'Change my wallpaper','Click Settings','Open Firefox'):
            self.assertTrue(desktop_intent(x),x)
        self.assertFalse(desktop_intent('How do I click a button?'))
        self.assertTrue(mouse_intent('Can you click Appearance?'))
        self.assertFalse(mouse_intent('How do I click Appearance?'))
    def test_action_schema(self):
        for x in ('{"action":"click","target":"test","x":1000,"y":10}','{"action":"click","target":"test","x":true,"y":10}','{"action":"type","target":"x"}','{"action":"click","target":"x","x":1,"y":2,"extra":1}'):
            with self.assertRaises(ValueError): parse_action(x)
        self.assertEqual(parse_action('{"action":"move","target":"test","x":20,"y":10}')['x'],20)
    def test_stale_frame(self):
        a,b=img('red'),img('blue'); self.assertTrue(stable_target(a,a,500,500)); self.assertFalse(stable_target(a,b,500,500))
    def test_click_and_verify(self):
        session=Mock(); session.frame.return_value=img('red')
        model=Mock(side_effect=['{"action":"click","target":"Appearance","x":150,"y":200}','{"action":"done","target":"Appearance visible"}'])
        r=navigate(session,'Click Appearance',model,Mock(),lambda:False,lambda _:False)
        session.request.assert_called_once_with('click',x=150,y=200); self.assertEqual(r['status'],'vision reports done')
    def test_changed_target_never_clicked(self):
        session=Mock(); session.frame.side_effect=[img('red'),img('blue')]; model=Mock(side_effect=['{"action":"click","target":"Appearance","x":150,"y":200}','{"action":"stop","target":"screen changed"}'])
        r=navigate(session,'Click Appearance',model,Mock(),lambda:False,lambda _:False); session.request.assert_not_called()
    def test_single_click_limit(self):
        session=Mock(); session.frame.return_value=img('red'); model=Mock(side_effect=['{"action":"click","target":"one","x":150,"y":200}','{"action":"click","target":"two","x":250,"y":200}'])
        r=navigate(session,'Click Appearance',model,Mock(),lambda:False,lambda _:False); self.assertEqual(len(r['actions']),1)
    def test_cancelled(self):
        session=Mock(); session.frame.return_value=img('red')
        with self.assertRaises(InterruptedError): navigate(session,'Click Appearance',Mock(),Mock(),lambda:True,lambda _:True)
        session.request.assert_not_called()
    def test_live_permission(self):
        live=Mock(return_value={'status':'ok'}); approve=Mock(return_value=True)
        d=DesktopTools(approve,live=live,live_allowed=lambda:False); self.assertIn('error',d.navigate_screen('click')); live.assert_not_called()
        d=DesktopTools(approve,live=live,live_allowed=lambda:True); self.assertEqual(d.navigate_screen('click')['status'],'ok'); self.assertIn('error',d.navigate_screen('click again')); approve.assert_called_once()
    def test_active_capture_flag(self):
        def fake(args,**kw):
            self.assertIn('-a',args); self.assertNotIn('-f',args); Image.new('RGB',(10,10)).save(Path(args[-1])); return Mock(returncode=0)
        with patch('tools.built_in.screen.shutil.which',return_value='/usr/bin/spectacle'),patch('tools.built_in.screen.subprocess.run',side_effect=fake): capture_screen(active=True)
    def test_live_privacy(self):
        class Client:
            n=0
            def stream(self,model,messages,tools=None):
                self.n+=1
                if self.n==1:
                    for name in ('desktop_navigate_screen','web_search'):
                        yield 'tool_call',{'function':{'name':name,'arguments':{'query':'Appearance'}}}
                else: yield 'text','done'
                yield 'done','stop'
        s=ChatSession(Client(),'test'); s.desktop_enabled=True; s.web_enabled=True
        live=Mock(return_value={'status':'ok'}); web=Mock(return_value={})
        DesktopTools(lambda *a:True,live=live,live_allowed=s.mouse_control_allowed).register(s.registry)
        s.registry._tools['web_search']=('search',web)
        list(s.ask('Click Appearance')); live.assert_called_once(); web.assert_not_called(); self.assertTrue(s.attachment_private)
    def test_implicit_visual_prefetch(self):
        class Client:
            def stream(self,model,messages,tools=None):
                self.messages=messages; self.tools=tools
                yield 'text','Observed'; yield 'done','stop'
        c=Client(); s=ChatSession(c,'test'); s.desktop_enabled=True; s.prefetch_visual=True; s.web_enabled=True
        screen=Mock(return_value={'observation':'test window'})
        DesktopTools(lambda *a:True,screen=screen,screen_allowed=s.screen_capture_allowed).register(s.registry)
        list(s.ask('What does this say?')); screen.assert_called_once(); self.assertIn('test window',c.messages[0]['content']); self.assertTrue(s.attachment_private)
        self.assertNotIn('desktop_inspect_screen',[x['function']['name'] for x in c.tools]); self.assertNotIn('web_search',[x['function']['name'] for x in c.tools])
