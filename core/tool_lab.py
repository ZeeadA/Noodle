"""Restricted experimental pure-function runner, adapted from the finalist benchmark.
No generated code is imported by the host or registered as a tool.
"""
import ast, json, os, pathlib, re, shutil, signal, subprocess, tempfile
DEFAULT_SPEC = "Write solve(rows) to group settled transactions by account and sum their integer amount. Ignore other statuses. Keep zero totals. Do not modify inputs. Each row has account, amount, status."
DEFAULT_CASES = [([[{'account':'a','amount':5,'status':'settled'},{'account':'a','amount':-5,'status':'settled'},{'account':'b','amount':7,'status':'pending'}]],{'a':0}),([[]],{}),([[{'account':'a','amount':3,'status':'settled'},{'account':'b','amount':-2,'status':'settled'}]],{'a':3,'b':-2})]

def check_cases(raw):
    if len(raw)>24000: raise ValueError('Tests too large')
    cases=json.loads(raw,parse_constant=lambda x: (_ for _ in ()).throw(ValueError('Non-finite JSON number')))
    if not isinstance(cases,list) or not 1<=len(cases)<=20: raise ValueError('Provide 1–20 tests.')
    if any(not isinstance(c,list) or len(c)!=2 or not isinstance(c[0],list) for c in cases): raise ValueError('Each test must be [arguments, expected].')
    return cases

def extract_source(text):
    text=text.strip()
    m=re.fullmatch(r'```(?:python|py)?\s*\n([\s\S]*?)\n```',text,re.I)
    return m.group(1).strip() if m else text

def evaluate(source,cases):
    return sandbox_run(source,cases)

SAFE_IMPORTS={'collections','heapq','itertools','math','re','functools','bisect','typing','operator','string'}
BLOCK_NAMES={'open','exec','eval','compile','input','breakpoint','globals','locals','vars','getattr','setattr','delattr','dir','help','exit','quit','__import__','memoryview','print'}
def validate_code(source):
    if len(source)>40000:raise ValueError('source exceeds limit')
    try: tree=ast.parse(source)
    except SyntaxError as e: raise ValueError(str(e)) from e
    if not any(isinstance(n,ast.FunctionDef) and n.name=='solve' for n in tree.body):raise ValueError('missing solve function')
    for node in ast.walk(tree):
        if isinstance(node,ast.Import) and any(a.name not in SAFE_IMPORTS for a in node.names):raise ValueError('import outside allowlist')
        if isinstance(node,ast.ImportFrom) and (node.level or node.module not in SAFE_IMPORTS):raise ValueError('import outside allowlist')
        if isinstance(node,ast.Attribute) and node.attr.startswith('_'):raise ValueError('private attribute access')
        if isinstance(node,ast.Name) and (node.id.startswith('__') or node.id in BLOCK_NAMES):raise ValueError('restricted name')
    return tree

HARNESS='''import json,copy
from candidate import solve
with open('/work/cases.json') as f: tests=json.load(f)
for args,expected in tests:
    before=copy.deepcopy(args)
    try:
        actual=solve(*args)
        # Canonical JSON normalizes dictionary order, but retains bool/int differences.
        ok=json.dumps(actual,sort_keys=True,allow_nan=False)==json.dumps(expected,sort_keys=True,allow_nan=False) and args==before
        print(json.dumps({'ok':ok,'actual':actual}),flush=True)
    except Exception as e:
        print(json.dumps({'ok':False,'error':type(e).__name__}),flush=True)
'''
def sandbox_cmd(work):
    cmd=['bwrap','--unshare-all','--die-with-parent','--new-session','--cap-drop','ALL','--clearenv','--ro-bind','/usr','/usr']
    for p in ('/bin','/sbin','/lib','/lib64'):
        if os.path.islink(p):cmd+=['--symlink',os.readlink(p),p]
        elif os.path.isdir(p):cmd+=['--ro-bind',p,p]
    return cmd+['--proc','/proc','--dev','/dev','--tmpfs','/tmp','--ro-bind',str(work),'/work','--chdir','/work','--setenv','HOME','/tmp','--setenv','PATH','/usr/bin','--setenv','PYTHONPATH','/work','/usr/bin/python3','-B','/work/harness.py']

def sandbox_run(source,tests):
    validate_code(source)
    with tempfile.TemporaryDirectory(prefix='noodle-code-') as td:
        work=pathlib.Path(td);(work/'candidate.py').write_text(source);(work/'cases.json').write_text(json.dumps(tests));(work/'harness.py').write_text(HARNESS)
        with tempfile.TemporaryFile() as output:
            # No preexec_fn: threaded benchmark monitor makes it unsafe. Apply limits via prlimit wrapper.
            cmd=['prlimit','--cpu=3:4','--as=402653184:402653184','--fsize=262144:262144','--core=0:0','--nofile=32:32','--']+sandbox_cmd(work)
            p=subprocess.Popen(cmd,stdout=output,stderr=output,stdin=subprocess.DEVNULL,start_new_session=True)
            try:p.wait(timeout=8)
            except subprocess.TimeoutExpired:
                os.killpg(p.pid,signal.SIGKILL);p.wait();return {'passed':0,'total':len(tests),'error':'execution timeout'}
            output.seek(0);raw=output.read(262144).decode(errors='replace')
        if p.returncode!=0:return {'passed':0,'total':len(tests),'error':f'sandbox/worker exit {p.returncode}','output':raw[:2000]}
        try:rows=[json.loads(line) for line in raw.splitlines()]
        except ValueError:return {'passed':0,'total':len(tests),'error':'unexpected worker output','output':raw[:2000]}
        if len(rows)!=len(tests) or any(not isinstance(row,dict) or type(row.get('ok')) is not bool for row in rows):return {'passed':0,'total':len(tests),'error':'invalid worker results'}
        return {'passed':sum(row['ok'] for row in rows),'total':len(tests),'cases':rows}

def sandbox_preflight():
    if not shutil.which('bwrap') or not shutil.which('prlimit'):raise RuntimeError('Install sandbox first: sudo dnf install bubblewrap util-linux -y')
    r=sandbox_run('def solve(x):\n return x+1', [([2],3)])
    if r['passed']!=1:raise RuntimeError('Sandbox preflight failed; generated code will NOT run. '+json.dumps(r))
