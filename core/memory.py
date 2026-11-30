"""Conversation-scoped SQLite memory. Global notes require explicit opt-in."""
import os
import json
import re
import sqlite3
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1] / 'memory_data'
STOP = set('a an the i you me my your is are was were do does did it of for to in on and or what how why can could would should have has had this that about tell remember recall know please'.split())
def terms(text):
    return set(re.findall(r'[^\W_]+', text.casefold())) - STOP

class MemoryStore:
    def __init__(self, path=ROOT / 'memory.sqlite3'):
        path = Path(path)
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if path.parent.is_symlink() or path.is_symlink():
            raise OSError('Memory storage must not be a symbolic link')
        os.chmod(path.parent, 0o700)
        fd = os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        try: os.fchmod(fd, 0o600)
        finally: os.close(fd)
        self.db = sqlite3.connect(path, timeout=5)
        self.db.execute('PRAGMA foreign_keys=ON')
        self.db.execute('PRAGMA secure_delete=ON')
        try:
            self.db.execute('BEGIN IMMEDIATE')
            self.db.execute('CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL)')
            self.db.execute('CREATE TABLE IF NOT EXISTS conversations(id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL)')
            self.db.execute('CREATE TABLE IF NOT EXISTS chat_exchanges(id INTEGER PRIMARY KEY AUTOINCREMENT, conversation_id INTEGER NOT NULL REFERENCES conversations(id) ON DELETE CASCADE, prompt TEXT NOT NULL, answer TEXT NOT NULL)')
            self.db.execute('CREATE TABLE IF NOT EXISTS chat_notes(id INTEGER PRIMARY KEY AUTOINCREMENT, conversation_id INTEGER REFERENCES conversations(id) ON DELETE CASCADE, text TEXT NOT NULL)')
            columns = {r[1] for r in self.db.execute('PRAGMA table_info(chat_exchanges)')}
            for column in ('thinking', 'sources'):
                if column not in columns:
                    self.db.execute(f"ALTER TABLE chat_exchanges ADD COLUMN {column} TEXT NOT NULL DEFAULT ''")
            self.db.execute('CREATE INDEX IF NOT EXISTS chat_exchanges_scope ON chat_exchanges(conversation_id,id)')
            self.db.execute('CREATE INDEX IF NOT EXISTS chat_notes_scope ON chat_notes(conversation_id,id)')
            tables = {r[0] for r in self.db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if 'exchanges' in tables or 'notes' in tables:
                cid = self.db.execute("INSERT INTO conversations(title) VALUES ('Previous conversation')").lastrowid
                if 'exchanges' in tables:
                    self.db.execute('INSERT INTO chat_exchanges(conversation_id,prompt,answer) SELECT ?,prompt,answer FROM exchanges ORDER BY id',(cid,))
                    self.db.execute('DROP TABLE exchanges')
                if 'notes' in tables:
                    self.db.execute('INSERT INTO chat_notes(conversation_id,text) SELECT ?,text FROM notes ORDER BY id',(cid,))
                    self.db.execute('DROP TABLE notes')
                self.db.execute("INSERT OR REPLACE INTO settings VALUES ('active_chat',?)",(str(cid),))
            row = self.db.execute("SELECT c.id FROM conversations c JOIN settings s ON s.key='active_chat' AND s.value=CAST(c.id AS TEXT)").fetchone()
            if row is None:
                row = self.db.execute('SELECT id FROM conversations ORDER BY id DESC LIMIT 1').fetchone()
            self.active_id = row[0] if row else self.db.execute("INSERT INTO conversations(title) VALUES ('New chat')").lastrowid
            self.db.execute("INSERT OR REPLACE INTO settings VALUES ('active_chat',?)",(str(self.active_id),))
            self.db.commit()
        except BaseException:
            self.db.rollback(); self.db.close(); raise
    def close(self): self.db.close()
    def chats(self):
        return self.db.execute('SELECT id,title FROM conversations ORDER BY id DESC').fetchall()
    def new_chat(self, title='New chat'):
        title = self._title(title)
        with self.db:
            return self.db.execute('INSERT INTO conversations(title) VALUES (?)',(title,)).lastrowid
    @staticmethod
    def _title(title):
        title = ' '.join(title.split())
        if not 1 <= len(title) <= 120: raise ValueError('Title must contain 1 to 120 characters')
        return title
    def select_chat(self, cid):
        if not self.db.execute('SELECT 1 FROM conversations WHERE id=?',(cid,)).fetchone(): raise ValueError('Chat not found')
        with self.db: self.db.execute("INSERT OR REPLACE INTO settings VALUES ('active_chat',?)",(str(cid),))
        self.active_id = cid
    def rename_chat(self, title):
        self.rename_chat_id(self.active_id,title)
    def rename_chat_id(self,cid,title):
        with self.db: self.db.execute('UPDATE conversations SET title=? WHERE id=?',(self._title(title),cid))
    def delete_chat(self, cid):
        replacement = self.active_id
        with self.db:
            if not self.db.execute('DELETE FROM conversations WHERE id=?',(cid,)).rowcount: raise ValueError('Chat not found')
            if cid == self.active_id:
                row = self.db.execute('SELECT id FROM conversations ORDER BY id DESC LIMIT 1').fetchone()
                replacement = row[0] if row else self.db.execute("INSERT INTO conversations(title) VALUES ('New chat')").lastrowid
                self.db.execute("INSERT OR REPLACE INTO settings VALUES ('active_chat',?)",(str(replacement),))
        self.active_id = replacement
    def enabled(self):
        row = self.db.execute("SELECT value FROM settings WHERE key='enabled'").fetchone()
        return row is None or row[0]=='on'
    def set_enabled(self, enabled):
        with self.db: self.db.execute("INSERT OR REPLACE INTO settings VALUES ('enabled',?)",('on' if enabled else 'off',))
    def append(self, prompt, answer, thinking="", sources=None):
        with self.db:
            self.db.execute('INSERT INTO chat_exchanges(conversation_id,prompt,answer,thinking,sources) VALUES (?,?,?,?,?)',(self.active_id,prompt,answer,thinking,json.dumps(sources or [], ensure_ascii=True)))
            from core.attachments import unpack
            title=' '.join(unpack(prompt)[0].split())[:70] or 'New chat'
            self.db.execute("UPDATE conversations SET title=? WHERE id=? AND title='New chat'",(title,self.active_id))
    def has_attachments(self):
        from core.attachments import MARK
        return bool(self.db.execute("SELECT 1 FROM chat_exchanges WHERE conversation_id=? AND instr(prompt,?)>0 LIMIT 1",(self.active_id,MARK)).fetchone())
    def transcript(self):
        rows = self.db.execute('SELECT prompt,answer,thinking,sources FROM chat_exchanges WHERE conversation_id=? ORDER BY id',(self.active_id,))
        return [(p,a,t,json.loads(s) if s else []) for p,a,t,s in rows]
    def recent(self):
        return [m for p,a in reversed(self.db.execute('SELECT prompt,answer FROM chat_exchanges WHERE conversation_id=? ORDER BY id DESC LIMIT 4',(self.active_id,)).fetchall()) for m in ({'role':'user','content':p},{'role':'assistant','content':a})]
    def clear_chat(self):
        with self.db:
            self.db.execute('DELETE FROM chat_exchanges WHERE conversation_id=?',(self.active_id,))
            self.db.execute('DELETE FROM chat_notes WHERE conversation_id=?',(self.active_id,))
    def remember(self, text, global_note=False):
        text=text.strip()
        if not 1<=len(text)<=600: raise ValueError('Memory must contain 1 to 600 characters')
        scope=None if global_note else self.active_id
        with self.db:
            row=self.db.execute('SELECT id FROM chat_notes WHERE conversation_id IS ? AND text=?',(scope,text)).fetchone()
            return row[0] if row else self.db.execute('INSERT INTO chat_notes(conversation_id,text) VALUES (?,?)',(scope,text)).lastrowid
    def scoped_notes(self):
        return self.db.execute("SELECT id,text,CASE WHEN conversation_id IS NULL THEN 'global' ELSE 'chat' END FROM chat_notes WHERE conversation_id=? OR conversation_id IS NULL ORDER BY id DESC",(self.active_id,)).fetchall()
    def notes(self): return [(n,t) for n,t,_ in self.scoped_notes()]
    def forget(self, note_id):
        with self.db: return bool(self.db.execute('DELETE FROM chat_notes WHERE id=? AND (conversation_id=? OR conversation_id IS NULL)',(note_id,self.active_id)).rowcount)
    def recall(self,prompt):
        query=terms(prompt); candidates=[]
        for nid,text,scope in self.scoped_notes()[:500]:
            score=len(query & terms(text))
            if score: candidates.append((score,1,nid,text[:500],scope))
        for rid,text in self.db.execute('SELECT id,prompt FROM chat_exchanges WHERE conversation_id=? ORDER BY id DESC LIMIT 500 OFFSET 4',(self.active_id,)):
            score=len(query & terms(text))
            if score: candidates.append((score,0,rid,text[:400],'chat'))
        candidates.sort(reverse=True); result=[]
        for _,kind,_,text,scope in candidates[:4]:
            if sum(len(x['text']) for x in result)+len(text)<=900:
                result.append({'kind':('global saved note' if scope=='global' else 'user saved note') if kind else 'past user message','text':text})
        return result

def bounded_history(history, budget=3200):
    """Keep complete recent pairs, bounded independently of disk history."""
    pairs=[]
    for i in range(len(history)-2,-1,-2):
        pair=history[i:i+2]
        size=sum(len(m['content']) for m in pair)
        if size>budget:
            if not pairs:
                pairs.append([dict(m,content=m['content'][:1450]+(' [excerpt]' if len(m['content'])>1450 else '')) for m in pair])
            break
        pairs.append(pair)
        budget-=size
    return [m for pair in reversed(pairs) for m in pair]
