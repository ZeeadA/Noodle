import tempfile,unittest
from pathlib import Path
from core.memory import MemoryStore
from core.chat import ChatSession
class Client:
    def stream(self,*args,**kwargs):
        yield 'thinking','actual reasoning'; yield 'text','answer'; yield 'done','stop'
class DesktopStorageTests(unittest.TestCase):
    def test_metadata_scope(self):
        with tempfile.TemporaryDirectory() as d:
            s=MemoryStore(Path(d)/'memory.sqlite3')
            a=s.active_id
            list(ChatSession(Client(),'test',memory=s).ask('first'))
            self.assertEqual(s.transcript()[0][2],'actual reasoning')
            s.append('test','reply','private',[{'url':'https://example.com'}])
            b=s.new_chat(); s.select_chat(b); self.assertEqual(s.transcript(),[])
            s.select_chat(a); self.assertEqual(s.transcript()[1][3],[{'url':'https://example.com'}])
            s.delete_chat(a); self.assertEqual(s.transcript(),[])
            self.assertEqual(s.db.execute('select count(*) from chat_exchanges').fetchone()[0],0)
            s.close()
    def test_reset(self):
        with tempfile.TemporaryDirectory() as d:
            s=MemoryStore(Path(d)/'memory.sqlite3'); s.append('a','b','c',[{'url':'x'}]); s.clear_chat(); self.assertEqual(s.transcript(),[]); s.close()
