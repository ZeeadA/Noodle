"""Render supported LaTeX math locally, without browser scripts or network."""
import io
import re
# Protect fenced code and inline code before looking for math delimiters.
PATTERN=re.compile(r'(```[\s\S]*?```|~~~[\s\S]*?~~~|`[^`\n]*`)|(\\\[[\s\S]*?\\\]|\\\([^\n]*?\\\)|\$\$[\s\S]*?\$\$|(?<![\w$])\$(?![\s\d])[^$\n]+?\$)')

def formulas(text):
    found=[]
    def sub(m):
        if m.group(1): return m.group(0)
        raw=m.group(2); block=raw.startswith(('\\[','$$')); n=2 if raw.startswith(('\\','$$')) else 1
        expr=raw[n:-n].strip(); marker=f'NOODLEMATHPLACEHOLDER{len(found)}END'; found.append((marker,expr,block,raw))
        return '\n\n'+marker+'\n\n' if block else marker
    return PATTERN.sub(sub,text),found

def render_png(expr):
    if not expr or len(expr)>600: raise ValueError('Formula too long')
    from matplotlib.mathtext import math_to_image
    from matplotlib import rc_context
    from matplotlib.font_manager import FontProperties
    expr=expr.replace(r'\displaystyle','').replace(r'\dfrac',r'\frac').replace(r'\tfrac',r'\frac').replace(r'\bigl','').replace(r'\bigr','').replace(r'\Bigl','').replace(r'\Bigr','')
    if expr.startswith(r'\boxed{') and expr.endswith('}'): expr=expr[7:-1]
    out=io.BytesIO()
    with rc_context({'savefig.transparent':True}):
        math_to_image('$'+expr+'$',out,prop=FontProperties(size=13),dpi=140,format='png',color='#ededed')
    return out.getvalue()
