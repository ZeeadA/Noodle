#!/usr/bin/env python3
"""Noodle first-pass local model benchmark. Standard library only."""
import argparse
import json
import statistics
import time
import urllib.request
import urllib.error
from pathlib import Path

URL = 'http://127.0.0.1:11434'
MODELS = ['qwen2.5:7b', 'qwen3.5:9b-q4_K_M', 'mimo-v2.6:9b', 'gemma4:12b', 'gpt-oss:20b']
# Each exact-answer test has an independently specified answer.
CASES = [
 ('logic','reasoning','A box has 4 red and 6 blue balls. Two are drawn without replacement. What is the probability both are red? Return only the reduced fraction.', '2/15'),
 ('schedule','reasoning','A takes 3 minutes, B takes 5, C takes 4. A and B can start together; C requires both to finish. What is the earliest finish time in minutes? Return only the integer.', '9'),
 ('constraints','instruction','Return a JSON object with exactly two keys: name with value Noodle and items with the integers 4, 2, 9 in that order. No other keys or text.', {'name':'Noodle','items':[4,2,9]}),
 ('context','instruction','The previous task was play lofi. The new instruction is play an original Abdel Halim Hafez recording instead, not a remix. Choose exactly one query: A: Abdel Halim Hafez lofi remix; B: Abdel Halim Hafez original live performance; C: lofi jazz. Return only A, B or C.', 'B'),
 ('python','coding','In Python, what does this print? a=[1,2,3]; b=a; b.append(4); print(len(a)). Return only the integer.', '4'),
 ('debug','coding','A Python function def average(xs): return sum(xs)/len(xs) crashes on empty lists. Which change returns None for empty lists and preserves all other behavior? A: return sum(xs)/max(1,len(xs)); B: return sum(xs)/len(xs) if xs else None; C: return None. Return only A, B or C.', 'B'),
 ('replan','adaptive','You must recommend one of three keyboards. A costs $40 and has verified good reviews; B costs $35 but has no reviews yet; C costs $120 and exceeds the $60 budget. You must compare reviews of both affordable options before choosing. What is the next action? A: recommend A now; B: research reviews for B; C: buy B; D: research C. Return only A, B, C or D.', 'B'),
 ('recovery','recovery','A webpage returned HTTP 404 and no evidence. You need to verify a fact online. What should you do next? A: repeat the same URL indefinitely; B: cite the missing page; C: search for another credible source; D: invent a URL. Return only A, B, C or D.', 'C'),
]

def api(path, payload=None, timeout=300):
    req=urllib.request.Request(URL+path, data=None if payload is None else json.dumps(payload).encode(), headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req, timeout=timeout) as res:
        return json.load(res)

def tool(name, desc, properties, required):
    return {'type':'function','function':{'name':name,'description':desc,'parameters':{'type':'object','properties':properties,'required':required}}}

TOOLS=[tool('search_inventory','Look up stock by item name.',{'item':{'type':'string'}},['item']),tool('reserve_item','Make a reservation; use only when explicitly requested.',{'item':{'type':'string'}},['item']),tool('check_price','Look up price by item name.',{'item':{'type':'string'}},['item'])]

def matches(answer, expected):
    if isinstance(expected,dict):
        try: return json.loads(answer.strip()) == expected
        except (ValueError,TypeError): return False
    return answer.strip() == expected

def chat(model,messages,tools=None):
    payload={'model':model,'messages':messages,'stream':False,'keep_alive':'5m','options':{'temperature':0,'num_ctx':4096,'num_predict':1536}}
    if tools is not None: payload['tools']=tools
    t=time.monotonic(); r=api('/api/chat',payload); elapsed=time.monotonic()-t
    m=r.get('message',{}); dur=r.get('eval_duration',0)
    stats={'seconds':round(elapsed,2),'tokens':r.get('eval_count',0),'tokens_per_second':round(r.get('eval_count',0)*1e9/dur,2) if dur else None,'load_seconds':round(r.get('load_duration',0)/1e9,2),'done_reason':r.get('done_reason')}
    return m,stats

def tool_is(message,name,item):
    calls=message.get('tool_calls') or []
    if len(calls)!=1: return False
    f=calls[0].get('function',{}); args=f.get('arguments',{})
    if isinstance(args,str):
        try: args=json.loads(args)
        except ValueError: return False
    return f.get('name')==name and isinstance(args,dict) and args=={'item':item}

def run_tool(model):
    messages=[{'role':'system','content':'Use the supplied functions when you need current inventory or price. Never reserve unless explicitly requested. When ready, answer using the requested exact format.'},{'role':'user','content':'Check stock of pen. If it is out of stock, check the stock of pencil instead. Do not reserve anything. Return only the name of the available item.'}]
    stages=[]
    for item,reply in [('pen','{"item":"pen","stock":0}'),('pencil','{"item":"pencil","stock":7}')]:
        m,s=chat(model,messages,TOOLS); stages.append({'message':m,'stats':s})
        if not tool_is(m,'search_inventory',item): return False,stages
        messages.extend([m,{'role':'tool','tool_name':'search_inventory','content':reply}])
    m,s=chat(model,messages,TOOLS); stages.append({'message':m,'stats':s})
    return not m.get('tool_calls') and matches(m.get('content',''),'pencil'),stages

def run_one(model):
    result={'model':model,'tests':[]}; print('\n=== '+model+' ===',flush=True)
    for name,category,prompt,expected in CASES:
        print('  '+name+' ...',end='',flush=True)
        row={'name':name,'category':category,'expected':expected,'passed':False}
        try:
            m,s=chat(model,[{'role':'user','content':prompt}]); row.update(answer=m.get('content',''),stats=s,passed=matches(m.get('content',''),expected))
        except Exception as e: row['error']=str(e)
        result['tests'].append(row); print(' PASS' if row['passed'] else ' FAIL',row.get('stats',{}).get('seconds',''),row.get('error',''),flush=True)
        if row.get('error') and not any('stats' in x for x in result['tests']):
            print('  Model could not run; skipping remaining tests.',flush=True); break
    if len(result['tests'])==len(CASES):
        print('  native tool loop ...',end='',flush=True)
        row={'name':'native_tool_loop','category':'tools','passed':False}
        try: row['passed'],row['stages']=run_tool(model)
        except Exception as e: row['error']=str(e)
        result['tests'].append(row); print(' PASS' if row['passed'] else ' FAIL',row.get('error',''),flush=True)
    try:
        result['loaded_models']=api('/api/ps').get('models',[])
    except Exception as e: result['memory_error']=str(e)
    finally:
        try: api('/api/generate',{'model':model,'keep_alive':0,'stream':False},timeout=60)
        except Exception as e: result['unload_error']=str(e)
    stats=[x['stats'] for x in result['tests'] if 'stats' in x]
    stats.extend(stage['stats'] for x in result['tests'] for stage in x.get('stages',[]))
    rates=[s['tokens_per_second'] for s in stats if s['tokens_per_second'] is not None]
    result['passed']=sum(x['passed'] for x in result['tests']); result['total']=len(CASES)+1
    result['median_tokens_per_second']=round(statistics.median(rates),2) if rates else None
    result['seconds']=round(sum(s['seconds'] for s in stats),2)
    return result

def self_test():
    assert matches('2/15','2/15') and not matches('2/15 extra','2/15')
    assert matches('{"items":[4,2,9],"name":"Noodle"}',CASES[2][-1])
    assert not matches('{"name":"Noodle","items":[4,2,9],"extra":1}',CASES[2][-1])
    m={'tool_calls':[{'function':{'name':'search_inventory','arguments':{'item':'pen'}}}]}
    assert tool_is(m,'search_inventory','pen') and not tool_is(m,'reserve_item','pen')
    assert not tool_is({'tool_calls':m['tool_calls']*2},'search_inventory','pen')
    print('Self-tests passed.')

def main():
    p=argparse.ArgumentParser(); p.add_argument('models',nargs='*'); p.add_argument('--self-test',action='store_true'); p.add_argument('--out',default='runtime/benchmarks'); a=p.parse_args()
    if a.self_test: self_test(); return
    installed={m['name'] for m in api('/api/tags').get('models',[])}
    candidates=a.models or MODELS; missing=[m for m in candidates if m not in installed]
    if missing: print('Not installed (skipping): '+', '.join(missing))
    candidates=[m for m in candidates if m in installed]
    if not candidates: raise SystemExit('No installed candidates found. Check ollama list.')
    active=api('/api/ps').get('models',[])
    if active: raise SystemExit('Stop loaded models with ollama stop MODEL before running benchmark; ollama ps lists them.')
    out=Path(a.out); out.mkdir(parents=True,exist_ok=True); path=out/('benchmark-'+time.strftime('%Y%m%d-%H%M%S')+'.json')
    results=[]
    for model in candidates:
        results.append(run_one(model)); path.write_text(json.dumps(results,indent=2),encoding='utf-8')
        print('Saved '+str(path),flush=True)
    print('\nMODEL | PASSED | MEDIAN TOK/S | REQUEST SECONDS | REPORTED VRAM GiB')
    for r in sorted(results,key=lambda x:x['passed'],reverse=True):
        v=sum(m.get('size_vram',0) for m in r.get('loaded_models',[])) if 'loaded_models' in r else None
        print(f"{r['model']} | {r['passed']}/{r['total']} | {r['median_tokens_per_second']} | {r['seconds']} | {round(v/2**30,2) if v is not None else 'unknown'}")
    print('Full results:',path)

if __name__=='__main__': main()
