import argparse
import json
import sys
from pathlib import Path
from .engine import scan, load, clone, Engine
from .algorithms import duplicates


def main(argv=None):
    parser=argparse.ArgumentParser(prog='codesearch',description='Index and analyze Python and Java repositories.')
    parser.add_argument('--repo',default='.',help='Local repository folder (before subcommand)')
    parser.add_argument('--json',action='store_true',help='Machine-readable output')
    sub=parser.add_subparsers(dest='command',required=True)
    p=sub.add_parser('index'); p.add_argument('url',nargs='?'); p.add_argument('--destination')
    p=sub.add_parser('search'); p.add_argument('query'); p.add_argument('--prefix',action='store_true')
    p=sub.add_parser('refs'); p.add_argument('name')
    p=sub.add_parser('duplicates'); p.add_argument('--window',type=int,default=24); p.add_argument('--limit',type=int,default=30)
    p=sub.add_parser('metrics'); p.add_argument('--min-complexity',type=int,default=1)
    sub.add_parser('unused'); sub.add_parser('symbols'); sub.add_parser('stats')
    p=sub.add_parser('graph'); p.add_argument('--dot',help='Write Graphviz DOT file')
    args=parser.parse_args(argv); root=Path(args.repo).resolve()
    try:
        if args.command=='index':
            if args.url: root=clone(args.url,args.destination)
            if not root.is_dir(): raise ValueError(f'Not a directory: {root}')
            files,result=scan(root); result.update(repository=str(root),symbols=sum(len(d['symbols']) for d in files.values()))
        else:
            engine=Engine(load(root)); cmd=args.command
            if cmd=='search': result=engine.index.search(args.query,args.prefix)
            elif cmd=='refs': result=engine.references(args.name)
            elif cmd=='duplicates': result=duplicates(engine.files,args.window)[:max(0,args.limit)]
            elif cmd=='metrics': result=sorted((s for s in engine.symbols if s['complexity'] is not None and s['complexity']>=args.min_complexity),key=lambda s:-s['complexity'])
            elif cmd=='unused': result=engine.unused()
            elif cmd=='symbols': result=engine.symbols
            elif cmd=='stats': result=dict(files=len(engine.files),symbols=len(engine.symbols),references=len(engine.refs),functions=sum(s['kind']=='function' for s in engine.symbols),classes=sum(s['kind']=='class' for s in engine.symbols))
            elif cmd=='graph':
                g=engine.graph(); result=dict(edges={k:sorted(v) for k,v in g.edges.items()},cycles=g.cycles(),topological_order=g.topological())
                if args.dot:
                    with open(args.dot,'w',encoding='utf-8') as f:
                        f.write('digraph dependencies {\n')
                        for k,vs in sorted(g.edges.items()):
                            f.write(f'  {json.dumps(k)};\n')
                            for v in sorted(vs): f.write(f'  {json.dumps(k)} -> {json.dumps(v)};\n')
                        f.write('}\n')
        if args.json: print(json.dumps(result,indent=2))
        elif isinstance(result,list):
            for item in result:
                if 'qualified' in item: print(f"{item['file']}:{item['line']}  {item['kind']:8} {item['qualified']}"+(f"  complexity={item['complexity']}" if item['complexity'] is not None else ''))
                elif 'caller' in item: print(f"{item['file']}:{item['line']}  {item['caller']} -> {item['name']}")
                else: print(json.dumps(item))
            print(f'{len(result)} result(s)')
        else: print(json.dumps(result,indent=2))
        return 0
    except (OSError,ValueError,RuntimeError) as e:
        print(f'Error: {e}',file=sys.stderr); return 1
    except Exception as e:
        print(f'Error: {e}',file=sys.stderr); return 1

if __name__=='__main__': raise SystemExit(main())
