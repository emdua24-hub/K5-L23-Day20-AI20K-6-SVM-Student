import numpy as np, json
from PIL import Image

def gray(i):
    return np.asarray(Image.open(f"frames/c10/c10_{i:03d}.jpg").convert("L"),dtype=np.float32)

def base(g, x, ylo, yhi, sign):
    """sign=-1: tren sang duoi toi (tuong sang -> duong toi). tra (y, do manh)"""
    best=(None,0)
    for y in range(ylo+5, yhi-5):
        above = g[y-5:y, x].mean()
        below = g[y+1:y+6, x].mean()
        d = (below-above)*sign
        if d > best[1]: best=(y,d)
    return best

XR=[760,860,960,1060,1160,1250]
XL=[120,200,280,360,440]
out={}
for i in range(1,21):
    g=gray(i)
    R=[(x,)+base(g,x,495,640,-1) for x in XR]
    L=[(x,)+base(g,x,540,719,-1) for x in XL]
    out[i]={"R":[(x,y,round(s,1)) for x,y,s in R],"L":[(x,y,round(s,1)) for x,y,s in L]}
    print(i,"R",[(x,y) for x,y,s in R],"L",[(x,y) for x,y,s in L])
json.dump(out,open("C:/Users/dthuo/AppData/Local/Temp/claude/s/340658586316/scratchpad/edges.json","w"))
