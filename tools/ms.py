import sys,struct,os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from res import load
def parse(path):
  R={tuple(p[:2]):b for p,b in load(path)}
  cm=R[('CMAP','CMAP')]
  # strings fixed 0x40 wchar? try null-split
  names=[]; i=0
  while i<len(cm):
    j=i
    while j<len(cm) and cm[j:j+2]!=b'\0\0': j+=2
    names.append(cm[i:j].decode('utf-16le')); i=((j+2)+7)&~7
  v=R[('VARIANT','NORMAL')]; props=[]; o=0
  while o+32<=len(v):
    h=struct.unpack_from('<8i',v,o)
    ln=0 if h[5] else h[7]
    props.append((o,h,v[o+32:o+32+ln])); o+=32+ln; o=(o+7)&~7
  return names,props,R
if __name__=='__main__':
  n,p,R=parse(sys.argv[1]); print(len(n),n[:12]); print(len(p))
  for o,h,d in p[:15]: print(o,h,d[:16].hex())
def check(path):
  n,p,R=parse(path)
  from collections import Counter
  bad=[x for x in p if not(200<=x[1][1]<=260 and 0<=x[1][2]<len(n))]
  print(path, 'props',len(p),'bad',len(bad), Counter(h[1] for o,h,d in p).most_common(20))
  for b in bad[:5]: print(b[0],b[1])
