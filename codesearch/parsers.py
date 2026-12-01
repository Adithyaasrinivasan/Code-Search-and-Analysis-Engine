"""Python AST and lightweight Java lexical analysis."""
import ast
import io
import re
import tokenize


def python_parse(source):
    tree = ast.parse(source)
    symbols, refs, imports = [], [], []
    class Visitor(ast.NodeVisitor):
        def __init__(self): self.scope = []
        def definition(self, node, kind):
            name = '.'.join(self.scope + [node.name])
            complexity = None
            if kind == 'function':
                def count(n):
                    if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
                        return 0
                    extra = int(isinstance(n, (ast.If, ast.For, ast.AsyncFor, ast.While, ast.IfExp, ast.ExceptHandler)))
                    if isinstance(n, ast.BoolOp): extra += len(n.values)-1
                    if isinstance(n, ast.comprehension): extra += 1 + len(n.ifs)
                    if isinstance(n, ast.Match): extra += sum(not (isinstance(c.pattern, ast.MatchAs) and c.pattern.pattern is None and c.guard is None) for c in n.cases)
                    return extra + sum(count(c) for c in ast.iter_child_nodes(n))
                complexity = 1 + sum(count(c) for c in node.body)
            symbols.append(dict(name=node.name, qualified=name, kind=kind, line=node.lineno, end=node.end_lineno, complexity=complexity))
            self.scope.append(node.name); self.generic_visit(node); self.scope.pop()
        def visit_FunctionDef(self, n): self.definition(n, 'function')
        visit_AsyncFunctionDef = visit_FunctionDef
        def visit_ClassDef(self, n): self.definition(n, 'class')
        def visit_Call(self, n):
            f=n.func
            if isinstance(f, (ast.Name, ast.Attribute)):
                refs.append(dict(name=f.id if isinstance(f, ast.Name) else f.attr, line=n.lineno, caller='.'.join(self.scope) or '<module>'))
            self.generic_visit(n)
        def visit_Import(self,n): imports.extend(a.name for a in n.names)
        def visit_ImportFrom(self,n):
            base='.'*n.level+(n.module or '')
            if base: imports.append(base)
            imports.extend(base+('' if base.endswith('.') or not base else '.')+a.name for a in n.names)
    Visitor().visit(tree)
    tokens=[t.string for t in tokenize.generate_tokens(io.StringIO(source).readline) if t.type not in (tokenize.COMMENT, tokenize.NL, tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT, tokenize.ENDMARKER, tokenize.ENCODING)]
    return dict(symbols=symbols, refs=refs, imports=imports, tokens=tokens, package='')

JAVA_TOKEN = re.compile(r'//[^\n]*|/\*[\s\S]*?\*/|"""[\s\S]*?"""|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|[A-Za-z_$][\w$]*|\d+(?:\.\d+)?|&&|\|\||->|::|[^\s]')
CONTROL = {'if','for','while','switch','catch','synchronized','try','return','throw','new','assert','super','this'}
IDENT = re.compile(r'^[A-Za-z_$][\w$]*$')

def java_parse(source):
    ts=[]; lines=[]; line=1; last=0
    for m in JAVA_TOKEN.finditer(source):
        line += source.count('\n',last,m.start()); v=m.group(); last=m.end()
        if not v.startswith(('//','/*')): ts.append(v); lines.append(line)
        line += v.count('\n')
    pairs={}; stack=[]
    for i,t in enumerate(ts):
        if t in ('{','('): stack.append((t,i))
        elif t in ('}',')') and stack and stack[-1][0]==('{' if t=='}' else '('):
            _,j=stack.pop(); pairs[j]=i
    symbols=[]; refs=[]; imports=[]; package=''; declarations=set(); classes=[]; methods=[]
    for i,t in enumerate(ts):
        if t in ('import','package'):
            j=i+1
            while j<len(ts) and ts[j]!=';': j+=1
            value=''.join(x for x in ts[i+1:j] if x!='static')
            if t=='package': package=value
            else: imports.append(value)
        if t in ('class','interface','enum','record') and i+1<len(ts) and IDENT.match(ts[i+1]):
            j=i+2
            while j<len(ts) and ts[j] not in ('{',';'): j+=1
            if j in pairs:
                name=ts[i+1]; parent=[c[2] for c in classes if c[0]<i<c[1]]; q='.'.join(parent+[name]); classes.append((j,pairs[j],name))
                symbols.append(dict(name=name,qualified=q,kind='class',line=lines[i],end=lines[pairs[j]],complexity=None))
    for i,t in enumerate(ts[:-1]):
        if not IDENT.match(t) or t in CONTROL or ts[i+1]!='(' or i+1 not in pairs: continue
        end=pairs[i+1]; j=end+1
        if j<len(ts) and ts[j]=='throws':
            while j<len(ts) and ts[j] not in ('{',';'): j+=1
        owners=[c for c in classes if c[0]<i<c[1]]
        if not owners or any(a<i<b for a,b,_ in methods): continue
        prev=ts[i-1] if i else ''
        if prev in ('.','::','new','=','return','->','@') or j>=len(ts) or ts[j] not in ('{',';'): continue
        owner=owners[-1][2]
        if not (IDENT.match(prev) or prev in (']','>') or t==owner): continue
        if ts[j]==';' and prev in CONTROL: continue
        if ts[j]=='{' and j not in pairs: continue
        stop=pairs[j] if ts[j]=='{' else j
        q='.'.join([c[2] for c in owners]+[t]); declarations.add(i); methods.append((j,stop,q))
        complexity=1+sum(x in ('if','for','while','catch','case','&&','||','?') for x in ts[j:stop]) if ts[j]=='{' else None
        symbols.append(dict(name=t,qualified=q,kind='function',line=lines[i],end=lines[stop],complexity=complexity))
    for i,t in enumerate(ts[:-1]):
        if i not in declarations and IDENT.match(t) and t not in CONTROL and ts[i+1]=='(':
            if i and ts[i-1] in ('class','record','interface','enum','@'): continue
            callers=[q for a,b,q in methods if a<i<b]
            refs.append(dict(name=t,line=lines[i],caller=callers[-1] if callers else '<class>'))
    return dict(symbols=symbols,refs=refs,imports=imports,tokens=ts,package=package)
