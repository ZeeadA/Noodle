import json
import unittest
from core.tool_lab import check_cases, extract_source, validate_code, DEFAULT_CASES
from interface.markdown_layout import repair_flat_tables

class ToolLabTests(unittest.TestCase):
    def test_cases(self):
        self.assertEqual(len(check_cases(json.dumps(DEFAULT_CASES))),3)
        for value in ('[]','[[1,2]]','[1]','[[[],NaN]]'):
            with self.assertRaises(ValueError): check_cases(value)
    def test_validate(self):
        self.assertTrue(validate_code('def solve(x):\n return x+1'))
        for source in ('import os\ndef solve(x): return x','def solve(x): return open(x)','def solve(x): return x.__class__','def solve(:'):
            with self.assertRaises(ValueError): validate_code(source)
    def test_extract(self):
        self.assertEqual(extract_source('```python\ndef solve(x): return x\n```'),'def solve(x): return x')
    def test_table(self):
        flat='| A | B | | --- | --- | | 1 | 2 |'
        self.assertEqual(repair_flat_tables(flat),'| A | B |\n| --- | --- |\n| 1 | 2 |\n')
        fenced='```text\n'+flat+'\n```'; self.assertEqual(repair_flat_tables(fenced),fenced)
