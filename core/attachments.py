"""Bounded, explicitly selected local uploads; stored only as chat excerpts."""
import base64
import io
import json
import re
import stat
from pathlib import Path

MARK='\n\n[NOODLE_LOCAL_ATTACHMENTS_V1]\n'
TEXT={'.txt','.md','.csv','.json','.py','.js','.ts','.html','.css','.xml','.yaml','.yml','.log','.ini','.toml','.c','.cpp','.h','.java','.sh','.sql'}
IMAGES={'.png','.jpg','.jpeg','.webp'}
MAX_BYTES=8*1024*1024
MAX_FILES=3
MAX_EXCERPT=3600

def pack(prompt, records):
    return prompt+MARK+json.dumps(records,ensure_ascii=False)

def unpack(prompt):
    if MARK not in prompt: return prompt,[]
    text,raw=prompt.split(MARK,1)
    try:
        records=json.loads(raw)
        if not isinstance(records,list) or not all(isinstance(r,dict) and isinstance(r.get('name'),str) and isinstance(r.get('excerpt'),str) for r in records): return prompt,[]
        return text,records
    except ValueError: return prompt,[]

def display_prompt(prompt):
    text,records=unpack(prompt)
    return text+ ('\n\n'+ '\n'.join('📎 '+r['name']+(' · excerpt' if r.get('truncated') else '') for r in records) if records else '')

def read_selected(path):
    p=Path(path)
    if not stat.S_ISREG(p.stat().st_mode): raise ValueError('Select a regular file.')
    if p.suffix.lower() not in TEXT|IMAGES: raise ValueError('Unsupported type: '+p.suffix)
    with p.open('rb') as f: data=f.read(MAX_BYTES+1)
    if len(data)>MAX_BYTES: raise ValueError('File exceeds 8 MiB: '+p.name)
    if p.suffix.lower() in IMAGES:
        from PIL import Image,ImageOps
        with Image.open(io.BytesIO(data)) as im:
            if im.width*im.height>24_000_000: raise ValueError('Image exceeds 24 megapixels.')
            im=ImageOps.exif_transpose(im).convert('RGB'); im.thumbnail((1600,1600))
            out=io.BytesIO(); im.save(out,format='JPEG',quality=90)
        return p.name, 'image', base64.b64encode(out.getvalue()).decode('ascii')
    if b'\x00' in data: raise ValueError('Binary file is not supported as text.')
    return p.name,'text',data.decode('utf-8-sig',errors='replace')

def tidy_title(text):
    text=' '.join(text.strip().split()).strip('"\'`# ')
    if not text or len(text)>80: return ''
    return text
