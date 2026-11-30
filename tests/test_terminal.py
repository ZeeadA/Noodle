import io
import unittest
from interface.terminal import Spinner, WordStream


class TerminalTests(unittest.TestCase):
    def test_chunked_word_wrap(self):
        out = io.StringIO()
        view = WordStream(out, width=12)
        for chunk in ['Hello wor', 'ld, he', 're is Noodle.']:
            view.feed(chunk)
        view.finish()
        self.assertEqual(out.getvalue(), 'Hello world,\nhere is\nNoodle.\n')

    def test_newlines_and_indentation(self):
        out = io.StringIO()
        view = WordStream(out, width=40)
        view.feed('def f():\n    return 2\n\nEnd.')
        view.finish()
        self.assertEqual(out.getvalue(), 'def f():\n    return 2\n\nEnd.\n')

    def test_non_tty_has_no_spinner(self):
        out = io.StringIO()
        spinner = Spinner(out)
        spinner.start()
        spinner.stop()
        self.assertEqual(out.getvalue(), '')

    def test_spinner_clears_line(self):
        class FakeTTY(io.StringIO):
            def isatty(self):
                return True
        out = FakeTTY()
        spinner = Spinner(out)
        spinner.start()
        spinner.stop()
        self.assertTrue(out.getvalue().endswith('\r\x1b[2K'))
        self.assertIsNone(spinner.thread)
        spinner.stop()
