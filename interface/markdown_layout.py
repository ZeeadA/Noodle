"""Conservative repair for flattened Markdown tables; leave fenced code alone."""
import re

def repair_flat_tables(text):
    out=[]; fence=None
    for line in text.splitlines(keepends=True):
        stripped=line.lstrip()
        mark=re.match(r'(`{3,}|~{3,})',stripped)
        if mark:
            token=mark.group(1)
            if fence is None: fence=token
            elif token[0]==fence[0] and len(token)>=len(fence): fence=None
            out.append(line); continue
        if not fence and stripped.startswith('|') and re.search(r'\|\s*\|\s*:?-{3,}',line):
            rows=re.split(r'(?<=\|)[ \t]+(?=\|)',line.rstrip('\n'))
            if len(rows)>=3 and re.fullmatch(r'\|(?:\s*:?-{3,}:?\s*\|)+',rows[1].strip()):
                out.append('\n'.join(r.strip() for r in rows)+'\n'); continue
        out.append(line)
    return ''.join(out)
