"""Terminal rendering independent of model inference."""
import itertools
import shutil
import sys
import threading
import unicodedata


def cells(text):
    return sum(0 if unicodedata.combining(c) else 2 if unicodedata.east_asian_width(c) in ('W', 'F') else 1 for c in text)


class Spinner:
    def __init__(self, out=None):
        self.out = sys.stdout if out is None else out
        self.stop_event = threading.Event()
        self.thread = None
        self.label = 'Noodle'

    def start(self):
        if self.out.isatty():
            self.thread = threading.Thread(target=self._animate, daemon=True)
            self.thread.start()

    def _animate(self):
        frames = '⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏'
        try:
            frames.encode(self.out.encoding or 'utf-8')
        except UnicodeError:
            frames = '|/-\\'
        for frame in itertools.cycle(frames):
            if self.stop_event.is_set():
                break
            self.out.write('\r\x1b[2K' + frame + ' ' + self.label)
            self.out.flush()
            if self.stop_event.wait(0.08):
                break

    def stop(self):
        if self.thread is not None:
            self.stop_event.set()
            self.thread.join()
            self.thread = None
            self.out.write('\r\x1b[2K')
            self.out.flush()


class WordStream:
    """Buffer incomplete words, preserve newlines and indentation."""
    def __init__(self, out=None, width=None):
        self.out = sys.stdout if out is None else out
        self.width = width
        self.column = 0
        self.word = ''
        self.space = ''

    def _width(self):
        return self.width or max(10, min(100, shutil.get_terminal_size((100, 24)).columns - 1))

    def _emit(self, text):
        self.out.write(text)
        self.column = 0 if text.endswith('\n') else self.column + cells(text)

    def _word(self):
        if not self.word:
            return
        if self.column and self.column + cells(self.space + self.word) > self._width():
            self._emit('\n')
            self.space = ''
        self._emit(self.space + self.word)
        self.word = self.space = ''

    def feed(self, text):
        for char in text:
            if char == '\n':
                self._word()
                self.space = ''
                self._emit('\n')
            elif char == '\t' or char == ' ':
                self._word()
                self.space += '    ' if char == '\t' else char
            elif char.isprintable():
                self.word += char
        self.out.flush()

    def finish(self):
        self._word()
        if self.column:
            self._emit('\n')
        self.space = ''
        self.out.flush()
