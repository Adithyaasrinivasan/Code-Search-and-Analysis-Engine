import tempfile
import unittest
from pathlib import Path
from codesearch.parsers import python_parse,java_parse
from codesearch.algorithms import Index,Graph,duplicates
from codesearch.engine import scan,load,Engine

class Tests(unittest.TestCase):
    def test_python(self):
        d=python_parse('class A:\n def f(self,x):\n  if x and x>1: return g(x)\n  return 0\n')
        self.assertEqual(d['symbols'][1]['qualified'],'A.f'); self.assertEqual(d['symbols'][1]['complexity'],3); self.assertEqual(d['refs'][0]['name'],'g')
    def test_java(self):
        d=java_parse('package p; class A { int f(int x) { if(x>0) return g(x); return 0; } int g(int x) {return x;} }')
        self.assertEqual([s['name'] for s in d['symbols']],['A','f','g']); self.assertEqual(d['symbols'][1]['complexity'],2); self.assertEqual(d['refs'][0]['name'],'g')
    def test_trie(self):
        i=Index([dict(name='calculateTotal',qualified='A.calculateTotal',file='a.java',line=1)])
        self.assertEqual(len(i.search('calc',True)),1); self.assertEqual(i.search('calc'),[]); self.assertEqual(len(i.search('calculate total')),1)
    def test_graph(self):
        g=Graph({'a':{'b'},'b':set()}); self.assertEqual(g.topological(),['b','a']); self.assertEqual(g.cycles(),[])
        g=Graph({'a':{'b'},'b':{'a'}}); self.assertIsNone(g.topological()); self.assertEqual(g.cycles(),[['a','b','a']])
    def test_duplicates(self):
        d=duplicates({'a':{'tokens':['a','b','c']},'b':{'tokens':['a','b','c']}},3); self.assertEqual(len(d),1); self.assertEqual(len(d[0]['locations']),2)
    def test_cache(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'a.py'; p.write_text('def f(): pass\n'); _,s=scan(t); self.assertEqual(s['parsed'],1)
            _,s=scan(t); self.assertEqual(s['cache_hits'],1)
            p.write_text('def g(): pass\n'); _,s=scan(t); self.assertEqual(s['parsed'],1); self.assertEqual(Engine(load(t)).symbols[0]['name'],'g')
            p.unlink(); self.assertEqual(scan(t)[1]['files'],0)
    def test_dependencies(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t); (p/'a.py').write_text('import b\nb.f()\n'); (p/'b.py').write_text('def f(): pass\ndef g(): pass\n')
            e=Engine(scan(t)[0]); self.assertEqual(e.graph().edges['a.py'],{'b.py'}); self.assertEqual([s['name'] for s in e.unused()],['g'])
    def test_invalid(self):
        with tempfile.TemporaryDirectory() as t:
            (Path(t)/'bad.py').write_text('def :'); self.assertEqual(len(scan(t)[1]['errors']),1)

if __name__=='__main__': unittest.main()
