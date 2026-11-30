"""Local persistent conversation history and explicit memories; standard library only."""
import os
import re
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / 'memory_data'
STOP = set('a an the i you me my your is are was were do does did it of for to in on and or what how why can could would should have has had this that about tell remember recall know please'.split())


def terms(text):
    return set(re.findall(r"[^\W_]+", text.casefold())) - STOP


class MemoryStore:
    def __init__(self, path=ROOT / 'memory.sqlite3'):
        path = Path(path)
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if path.parent.is_symlink() or path.is_symlink():
            raise OSError('Memory storage must not be a symbolic link')
        os.chmod(path.parent, 0o700)
        fd = os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        try:
            os.fchmod(fd, 0o600)
        finally:
            os.close(fd)
        self.db = sqlite3.connect(path, timeout=5)
        self.db.execute('PRAGMA secure_delete=ON')
        self.db.executescript('''
            CREATE TABLE IF NOT EXISTS exchanges(id INTEGER PRIMARY KEY, prompt TEXT NOT NULL, answer TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS notes(id INTEGER PRIMARY KEY AUTOINCREMENT, text TEXT NOT NULL UNIQUE);
            CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
        ''')

    def close(self):
        self.db.close()

    def enabled(self):
        row = self.db.execute("SELECT value FROM settings WHERE key='enabled'").fetchone()
        return row is None or row[0] == 'on'

    def set_enabled(self, enabled):
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO settings VALUES ('enabled', ?)", ('on' if enabled else 'off',))

    def append(self, prompt, answer):
        with self.db:
            self.db.execute('INSERT INTO exchanges(prompt,answer) VALUES (?,?)', (prompt, answer))

    def recent(self):
        rows = self.db.execute('SELECT prompt,answer FROM exchanges ORDER BY id DESC LIMIT 4').fetchall()
        result = []
        for prompt, answer in reversed(rows):
            result.extend([{'role':'user','content':prompt}, {'role':'assistant','content':answer}])
        return result

    def clear_chat(self):
        with self.db:
            self.db.execute('DELETE FROM exchanges')

    def remember(self, text):
        text = text.strip()
        if not 1 <= len(text) <= 600:
            raise ValueError('Memory must contain 1 to 600 characters')
        with self.db:
            self.db.execute('INSERT OR IGNORE INTO notes(text) VALUES (?)', (text,))
        return self.db.execute('SELECT id FROM notes WHERE text=?', (text,)).fetchone()[0]

    def notes(self):
        return self.db.execute('SELECT id,text FROM notes ORDER BY id DESC').fetchall()

    def forget(self, note_id):
        with self.db:
            return bool(self.db.execute('DELETE FROM notes WHERE id=?', (note_id,)).rowcount)

    def recall(self, prompt):
        query = terms(prompt)
        candidates = []
        for note_id,text in self.db.execute('SELECT id,text FROM notes ORDER BY id DESC LIMIT 500'):
            score = len(query & terms(text))
            if score:
                candidates.append((score, 1, note_id, text[:500]))
        # Recall older user messages, not potentially incorrect old model answers.
        for row_id,text in self.db.execute('SELECT id,prompt FROM exchanges ORDER BY id DESC LIMIT 500 OFFSET 4'):
            score = len(query & terms(text))
            if score:
                candidates.append((score, 0, row_id, text[:400]))
        candidates.sort(reverse=True)
        result=[]
        for _,kind,_,text in candidates[:4]:
            entry = {'kind':'user saved note' if kind else 'past user message','text':text}
            if sum(len(x['text']) for x in result)+len(text)>900:
                continue
            result.append(entry)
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
