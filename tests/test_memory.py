import tempfile
import unittest
from pathlib import Path
from core.memory import MemoryStore, bounded_history
from core.chat import ChatSession

class Client:
    def stream(self, model, messages, tools=None):
        self.messages=messages
        yield 'thinking','not saved'
        yield 'text','reply'
        yield 'done','stop'

class MemoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=Path(self.tmp.name)/'memory_data'/'memory.sqlite3'
        self.store=MemoryStore(self.path)
    def tearDown(self):
        self.store.close()
        self.tmp.cleanup()
    def test_restart(self):
        s=ChatSession(Client(),'test',memory=self.store)
        list(s.ask('My project is Noodle'))
        self.store.close()
        self.store=MemoryStore(self.path)
        c=Client(); s=ChatSession(c,'test',memory=self.store)
        list(s.ask('What is my project?'))
        self.assertEqual(c.messages[1]['content'],'My project is Noodle')
        self.assertNotIn('not saved',str(self.store.recent()))
    def test_recall_and_forget(self):
        n=self.store.remember('Noodle prefers dark themes')
        self.assertEqual(self.store.remember('Noodle prefers dark themes'),n)
        self.assertEqual(self.store.recall('Noodle themes')[0]['text'],'Noodle prefers dark themes')
        self.assertTrue(self.store.forget(n))
        self.assertEqual(self.store.recall('Noodle themes'),[])
    def test_older_messages(self):
        self.store.append('My favorite song is zay el hawa','old answer')
        for i in range(5): self.store.append('other topic','answer')
        self.assertEqual(self.store.recall('favorite song')[0]['kind'],'past user message')
    def test_reset(self):
        self.store.remember('Noodle theme blue', global_note=True)
        self.store.append('hi','reply')
        s=ChatSession(Client(),'test',memory=self.store); s.reset()
        self.assertEqual(self.store.recent(),[])
        self.assertEqual(len(self.store.notes()),1)
    def test_off(self):
        self.store.append('saved','reply')
        c=Client(); s=ChatSession(c,'test',memory=self.store); s.set_memory(False)
        list(s.ask('private chat'))
        self.assertEqual(len(c.messages),2)
        self.assertEqual(len(self.store.recent()),2)
        self.assertFalse(self.store.enabled())
        s.set_memory(True)
        self.assertEqual(s.history[0]['content'],'saved')
    def test_incomplete(self):
        class Incomplete:
            def stream(self,*args,**kwargs):
                yield 'text','partial'; yield 'done','length'
        list(ChatSession(Incomplete(),'test',memory=self.store).ask('test'))
        self.assertEqual(self.store.recent(),[])
    def test_permissions(self):
        self.assertEqual(self.path.stat().st_mode & 0o777,0o600)
        self.assertEqual(self.path.parent.stat().st_mode & 0o777,0o700)
    def test_bounded_history(self):
        self.assertLessEqual(sum(len(m['content']) for m in bounded_history([{'content':'x'*9000},{'content':'x'*9000}])),3200)
