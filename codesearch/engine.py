"""Repository scanner, incremental cache and cross-file analysis."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import tokenize
from .parsers import python_parse, java_parse
from .algorithms import Index, Graph

SKIP={'.git','.codesearch','__pycache__','.venv','venv','node_modules','build','target','dist','.idea'}
VERSION=1

def scan(root):
    root=Path(root).resolve(); cache=root/'.codesearch'; cache.mkdir(exist_ok=True); path=cache/'index.json'
    try:
        old=json.loads(path.read_text(encoding='utf-8')); old=old['files'] if old['version']==VERSION else {}
    except (OSError,ValueError,KeyError): old={}
    files={}; errors=[]; hits=0; parsed=0
    for folder,dirs,names in os.walk(root):
        dirs[:]=sorted(d for d in dirs if d not in SKIP and not d.startswith('.') and not (Path(folder)/d).is_symlink())
        for name in sorted(names):
            p=Path(folder)/name
            if p.suffix not in ('.py','.java') or p.is_symlink(): continue
            rel=p.relative_to(root).as_posix()
            try:
                raw=p.read_bytes(); digest=hashlib.sha256(raw).hexdigest()
                if old.get(rel,{}).get('hash')==digest: files[rel]=old[rel]; hits+=1; continue
                if p.suffix=='.py':
                    with tokenize.open(p) as f: source=f.read()
                    data=python_parse(source)
                else: data=java_parse(raw.decode('utf-8-sig'))
                data['hash']=digest; files[rel]=data; parsed+=1
            except (OSError,ValueError,SyntaxError,UnicodeError,tokenize.TokenError if p.suffix=='.py' else ValueError) as e: errors.append({'file':rel,'error':str(e)})
    with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=cache,delete=False) as f:
        json.dump({'version':VERSION,'files':files},f); tmp=f.name
    os.replace(tmp,path)
    return files,{'files':len(files),'parsed':parsed,'cache_hits':hits,'errors':errors}

def load(root):
    p=Path(root)/'.codesearch/index.json'
    if not p.exists(): raise ValueError('No index. Run index first.')
    data=json.loads(p.read_text(encoding='utf-8'))
    if data['version']!=VERSION: raise ValueError('Index version changed; run index again.')
    return data['files']

def clone(url,destination=None):
    if not url.startswith(('https://github.com/','https://www.github.com/','git@github.com:')): raise ValueError('Provide a GitHub repository URL.')
    if destination is None:
        name=url.rstrip('/').split('/')[-1].removesuffix('.git')
        destination=Path.home()/'.codesearch-repos'/name
    destination=Path(destination).resolve()
    if destination.exists(): raise ValueError(f'Destination already exists: {destination}. Index it directly or choose a new destination.')
    destination.parent.mkdir(parents=True,exist_ok=True)
    subprocess.run(['git','clone','--depth','1','--',url,str(destination)],check=True)
    return destination

class Engine:
    def __init__(self,files):
        self.files=files
        self.symbols=[dict(s,file=p) for p,d in sorted(files.items()) for s in d['symbols']]
        self.refs=[dict(r,file=p) for p,d in sorted(files.items()) for r in d['refs']]
        self.index=Index(self.symbols)
    def references(self,name): return [r for r in self.refs if r['name']==name.split('.')[-1]]
    def unused(self):
        called={r['name'] for r in self.refs}
        return [s for s in self.symbols if s['kind']=='function' and s['name'] not in called and not s['name'].startswith('__') and s['name']!='main']
    def graph(self):
        modules={}; py_names={}
        for p,d in self.files.items():
            if p.endswith('.py'):
                parts=p[:-3].split('/'); parts=parts[:-1] if parts[-1]=='__init__' else parts
                names=['.'.join(parts)]
                if parts and parts[0]=='src': names.append('.'.join(parts[1:]))
                py_names[p]=names[-1]
                for n in names:
                    if n: modules.setdefault(n,set()).add(p)
            else:
                package=d['package']; name=Path(p).stem
                modules.setdefault((package+'.' if package else '')+name,set()).add(p)
        edges={p:set() for p in self.files}
        for p,d in self.files.items():
            for imp in d['imports']:
                if imp.startswith('.'):
                    level=len(imp)-len(imp.lstrip('.')); base=py_names.get(p,'').split('.')
                    if not p.endswith('__init__.py'): base=base[:-1]
                    if level>1: base=base[:max(0,len(base)-level+1)]
                    imp='.'.join(base+([imp[level:]] if imp[level:] else []))
                if imp.endswith('.*'):
                    for n,paths in modules.items():
                        if n.rpartition('.')[0]==imp[:-2]: edges[p].update(paths)
                    continue
                while imp:
                    if imp in modules: edges[p].update(modules[imp]); break
                    imp=imp.rpartition('.')[0]
            if p.endswith('.java'):
                # Infer same-package class use from lexical identifiers.
                tokens=set(d['tokens']); pkg=d['package']
                for n,paths in modules.items():
                    if n.rpartition('.')[0]==pkg and n.split('.')[-1] in tokens:
                        edges[p].update(q for q in paths if q.endswith('.java'))
            edges[p].discard(p)
        return Graph(edges)
