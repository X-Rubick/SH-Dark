import sys,struct,os
def load(p):
  d=open(p,'rb').read()
  pe=struct.unpack_from('<I',d,0x3c)[0]
  nsec=struct.unpack_from('<H',d,pe+6)[0]; osz=struct.unpack_from('<H',d,pe+20)[0]
  opt=pe+24; magic=struct.unpack_from('<H',d,opt)[0]
  dd=opt+(96 if magic==0x10b else 112)
  rva,size=struct.unpack_from('<II',d,dd+2*8)
  secs=[]
  so=opt+osz
  for i in range(nsec):
    vs,va,rs,ro=struct.unpack_from('<IIII',d,so+i*40+8); secs.append((va,max(vs,rs),ro))
  def off(r):
    for va,s,ro in secs:
      if va<=r<va+s: return r-va+ro
  base=off(rva)
  def name(n):
    if n&0x80000000:
      o=base+(n&0x7fffffff); l=struct.unpack_from('<H',d,o)[0]; return d[o+2:o+2+2*l].decode('utf-16le')
    return n
  def walk(o,path):
    ne,ni=struct.unpack_from('<HH',d,o+12)
    for i in range(ne+ni):
      n,t=struct.unpack_from('<II',d,o+16+i*8)
      if t&0x80000000: yield from walk(base+(t&0x7fffffff),path+[name(n)])
      else:
        r,s=struct.unpack_from('<II',d,base+t); yield path+[name(n)],d[off(r):off(r)+s]
  return list(walk(base,[]))
if __name__=='__main__':
  for p,b in load(sys.argv[1]): print(p[:2],len(b))
