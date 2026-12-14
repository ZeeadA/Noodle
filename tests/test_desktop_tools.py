import unittest
from unittest.mock import Mock, patch
from core.chat import ChatSession
from tools.built_in.desktop import DesktopTools, safe_url, modules

class DesktopTests(unittest.TestCase):
    def test_invalid_urls(self):
        for url in ['file:///etc/passwd','javascript:alert(1)','https://a:b@example.com','https://example.com\nhi','--help','https://example.com\\bad']:
            with self.assertRaises(ValueError): safe_url(url)
    def test_denial_blocks_subsequent_actions(self):
        approve=Mock(return_value=False); d=DesktopTools(approve)
        with patch.object(d,'launch') as launch:
            self.assertIn('error',d.open_url('https://example.com'))
            self.assertIn('error',d.open_url('https://example.org'))
            launch.assert_not_called(); approve.assert_called_once()
    def test_default_and_named_browser(self):
        d=DesktopTools(lambda *args: True)
        with patch.object(d,'launch',return_value={'status':'ok'}) as launch, patch('tools.built_in.desktop.apps',return_value={'firefox.desktop':{'browser':True,'name':'Firefox','path':'/usr/share/applications/firefox.desktop'}}):
            d.open_url('https://example.com'); launch.assert_called_with(['xdg-open','https://example.com'])
            d.open_url('firefox.desktop | https://example.com'); launch.assert_called_with(['gio','launch','/usr/share/applications/firefox.desktop','https://example.com'])
            self.assertIn('error',d.open_url('unknown.desktop | https://example.com'))
    def test_settings_allowlist(self):
        d=DesktopTools(lambda *args: True)
        with patch('tools.built_in.desktop.checked',return_value=' kcm_colors - Colors\n kcm_display - Display\n'), patch.object(d,'launch',return_value={'status':'ok'}) as launch:
            self.assertEqual(modules()['kcm_colors'],'Colors')
            self.assertIn('error',d.settings('--help'))
            d.settings('kcm_colors'); launch.assert_called_once_with(['systemsettings','kcm_colors'])
    def test_volume(self):
        d=DesktopTools(lambda *args: True)
        with patch('tools.built_in.desktop.checked',side_effect=['Volume: 0.80','','Volume: 0.25']) as checked:
            self.assertIn('error',d.volume('101')); checked.assert_not_called()
            self.assertEqual(d.volume('25')['after'],'Volume: 0.25')
            self.assertEqual(checked.call_args_list[1].args[0],['wpctl','set-volume','@DEFAULT_AUDIO_SINK@','25%'])
    def test_chat_tools_independent_of_web(self):
        class Client:
            def __init__(self): self.schemas=[]
            def stream(self,model,messages,tools=None):
                self.schemas.append(tools)
                if len(self.schemas)==1:
                    yield 'tool_call',{'function':{'name':'desktop_open_url','arguments':{'query':'https://example.com'}}}
                else: yield 'text','Dispatched'
                yield 'done','stop'
        c=Client(); s=ChatSession(c,'test'); d=DesktopTools(lambda *args:True); d.register(s.registry); s.desktop_enabled=True
        with patch.object(d,'launch',return_value={'status':'ok'}) as launch:
            self.assertIn(('text','Dispatched'),list(s.ask('Open example.com')))
            launch.assert_called_once()
        self.assertTrue(all(x['function']['name'].startswith('desktop_') for x in c.schemas[0]))
    def test_unadvertised_action_not_executed(self):
        class Client:
            count=0
            def stream(self,model,messages,tools=None):
                self.count+=1
                if self.count==1: yield 'tool_call',{'function':{'name':'desktop_open_url','arguments':{'query':'https://example.com'}}}
                else: yield 'text','No action'
                yield 'done','stop'
        s=ChatSession(Client(),'test'); d=DesktopTools(lambda *args:True); d.register(s.registry); s.web_enabled=True
        with patch.object(d,'launch') as launch:
            list(s.ask('Explain URLs')); launch.assert_not_called()
