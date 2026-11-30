import tempfile, unittest, sqlite3
from pathlib import Path
from core.memory import MemoryStore
from core.chat import ChatSession
class Client:
    def stream(self,model,messages,tools=None):
        self.messages=messages
        yield 'thinking','private thought'
        yield 'text','answer'
        yield 'done','stop'
class ConversationTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.path=Path(self.tmp.name)/'memory.sqlite3'; self.s=MemoryStore(self.path)
    def tearDown(self): self.s.close(); self.tmp.cleanup()
    def test_isolation(self):
        a=self.s.active_id; self.s.remember('purple secret'); self.s.append('purple project','reply')
        for i in range(5): self.s.append('other','answer')
        b=self.s.new_chat(); self.s.select_chat(b)
        self.assertEqual(self.s.recent(),[]); self.assertEqual(self.s.recall('purple'),[]); self.assertEqual(self.s.notes(),[])
        self.s.select_chat(a); self.assertEqual(len(self.s.recall('purple')),2)
    def test_delete(self):
        a=self.s.active_id; self.s.append('secret','answer'); self.s.remember('secret'); self.s.remember('approved global',True)
        self.s.delete_chat(a); self.assertNotEqual(self.s.active_id,a)
        self.assertEqual(self.s.db.execute('SELECT count(*) FROM chat_exchanges').fetchone()[0],0)
        self.assertEqual(self.s.db.execute('SELECT count(*) FROM chat_notes WHERE conversation_id IS NOT NULL').fetchone()[0],0)
        self.assertEqual(self.s.notes()[0][1],'approved global')
        with self.assertRaises(ValueError): self.s.select_chat(a)
    def test_switch_clears_live_state(self):
        client=Client(); session=ChatSession(client,'test',memory=self.s); list(session.ask('private secret'))
        session.last_sources=[{'title':'private source'}]; a=self.s.active_id
        session.switch_chat(self.s.new_chat()); self.assertEqual(session.history,[]); self.assertEqual(session.last_thinking,''); self.assertEqual(session.last_sources,[])
        list(session.ask('hello')); self.assertNotIn('private secret',str(client.messages)); session.switch_chat(a); self.assertEqual(session.history[0]['content'],'private secret')
    def test_reopen(self):
        b=self.s.new_chat('Second'); self.s.select_chat(b); self.s.append('persist','answer'); self.s.close(); self.s=MemoryStore(self.path)
        self.assertEqual(self.s.active_id,b); self.assertEqual(self.s.recent()[0]['content'],'persist')
    def test_migrate(self):
        p=Path(self.tmp.name)/'old.sqlite3'
        with sqlite3.connect(p) as db:
            db.executescript("CREATE TABLE exchanges(id INTEGER PRIMARY KEY,prompt TEXT,answer TEXT); INSERT INTO exchanges VALUES(1,'old','answer'); CREATE TABLE notes(id INTEGER PRIMARY KEY,text TEXT); INSERT INTO notes VALUES(1,'old note');")
        legacy=MemoryStore(p)
        try:
            self.assertEqual(legacy.recent()[0]['content'],'old'); self.assertEqual(legacy.scoped_notes()[0][2],'chat'); a=legacy.active_id
            legacy.select_chat(legacy.new_chat()); self.assertEqual(legacy.recent(),[]); self.assertEqual(legacy.notes(),[]); legacy.delete_chat(a)
        finally: legacy.close()
    def test_global_and_forget(self):
        local=self.s.remember('private'); self.s.remember('shared',True); self.s.select_chat(self.s.new_chat())
        self.assertFalse(self.s.forget(local)); self.assertEqual(self.s.notes()[0][1],'shared')
