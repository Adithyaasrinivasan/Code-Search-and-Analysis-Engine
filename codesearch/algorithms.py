"""Dependency-free search, rolling hash and graph algorithms."""
from collections import defaultdict, deque
import re

def words(s):
    s=re.sub(r'([a-z0-9])([A-Z])',r'\1 \2',s)
    return re.findall(r'[a-z0-9]+',s.lower())

class Trie:
    def __init__(self): self.root={}
    def add(self,word,idx):
        node=self.root
        for ch in word: node=node.setdefault(ch,{})
        node.setdefault('',set()).add(idx)
    def prefix(self,word):
        node=self.root
        for ch in word:
            if ch not in node: return set()
            node=node[ch]
        result=set(); stack=[node]
        while stack:
            n=stack.pop(); result.update(n.get('',())); stack.extend(v for k,v in n.items() if k)
        return result

class Index:
    def __init__(self,symbols):
        self.symbols=symbols; self.postings=defaultdict(set); self.trie=Trie()
        for i,s in enumerate(symbols):
            for w in set(words(s['qualified']+' '+s['file'])) | {s['name'].lower()}:
                self.postings[w].add(i); self.trie.add(w,i)
    def search(self,query,prefix=False):
        terms=words(query)
        if not terms: return []
        sets=[self.trie.prefix(w) if prefix else self.postings.get(w,set()) for w in terms]
        ids=set.intersection(*sets)
        return [self.symbols[i] for i in sorted(ids,key=lambda i:(self.symbols[i]['name'].lower()!=query.lower(),self.symbols[i]['file'],self.symbols[i]['line']))]

def duplicates(files,width=24):
    if width<2: raise ValueError('window must be at least 2')
    vocab={}; buckets=defaultdict(list); mask=(1<<64)-1; base=1000003; power=pow(base,width-1,1<<64)
    for path,data in sorted(files.items()):
        tokens=data['tokens']; ids=[vocab.setdefault(t,len(vocab)+1) for t in tokens]
        if len(ids)<width: continue
        h=0
        for x in ids[:width]: h=(h*base+x)&mask
        for i in range(len(ids)-width+1):
            if i: h=((h-ids[i-1]*power)*base+ids[i+width-1])&mask
            buckets[h].append((path,i))
    out=[]
    for locations in buckets.values():
        if len(locations)<2: continue
        verified=defaultdict(list)
        for path,i in locations: verified[tuple(files[path]['tokens'][i:i+width])].append((path,i))
        for seq,locs in verified.items():
            # Ignore overlapping occurrences within one file.
            kept=[]; last={}
            for path,i in locs:
                if i-last.get(path,-width)>=width: kept.append(dict(file=path,token_offset=i)); last[path]=i
            if len(kept)>1: out.append(dict(tokens=width,preview=' '.join(seq[:12]),locations=kept))
    return sorted(out,key=lambda g:(-len(g['locations']),g['locations'][0]['file'],g['locations'][0]['token_offset']))

class Graph:
    def __init__(self,edges): self.edges={k:set(v) for k,v in edges.items()}
    def cycles(self):
        color={}; found=[]
        for root in sorted(self.edges):
            if color.get(root): continue
            path=[root]; color[root]=1; stack=[iter(sorted(self.edges[root]))]
            while stack:
                v=next(stack[-1],None)
                if v is None: color[path.pop()]=2; stack.pop(); continue
                if color.get(v)==1: found.append(path[path.index(v):]+[v])
                elif not color.get(v): color[v]=1; path.append(v); stack.append(iter(sorted(self.edges.get(v,()))))
        return found
    def topological(self):
        # Dependencies precede importers.
        remaining={k:len(v) for k,v in self.edges.items()}; reverse=defaultdict(set)
        for k,vs in self.edges.items():
            for v in vs: reverse[v].add(k)
        queue=deque(sorted(k for k,v in remaining.items() if not v)); out=[]
        while queue:
            k=queue.popleft(); out.append(k)
            for v in sorted(reverse[k]):
                remaining[v]-=1
                if not remaining[v]: queue.append(v)
        return out if len(out)==len(remaining) else None
