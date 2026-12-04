import numpy as np, json, random
from PIL import Image
random.seed(1)
d=json.load(open("C:/Users/dthuo/AppData/Local/Temp/claude/s/340658586316/scratchpad/lanes.json"))

def peaks(g,y,w=22,thr=3.5,xmin=0,xmax=1280):
    row=g[y]; k=np.ones(2*w+1)/(2*w+1)
    bg=np.convolve(np.pad(row,(w,w),mode='edge'),k,mode='valid')
    dd=row-bg; out=[]
    for x in range(max(xmin,3),min(xmax,len(dd)-3)):
        if dd[x]>thr and dd[x]>=dd[x-1] and dd[x]>=dd[x+1]:
            if out and x-out[-1][0]<=6:
                if dd[x]>out[-1][1]: out[-1]=(x,float(dd[x]))
            else: out.append((x,float(dd[x])))
    return out

res={}
for i in range(1,21):
    g=np.asarray(Image.open(f"frames/c10/c10_{i:03d}.jpg").convert("L"),dtype=np.float32)
    mL,cL = d[str(i)][0]["m"], d[str(i)][0]["c"]
    pts=[]
    for y in range(518,720,3):
        xl = mL*y+cL
        for x,s in peaks(g,y,xmin=int(xl)+70,xmax=1279):
            pts.append((y,x,s))
    best=None
    for _ in range(6000):
        if len(pts)<2: break
        a,b=random.sample(pts,2)
        if abs(a[0]-b[0])<50: continue
        m=(b[1]-a[1])/(b[0]-a[0])
        if not (1.30<=m<=1.85): continue
        c=a[1]-m*a[0]
        if not (590<=m*520+c<=665): continue
        inl=[p for p in pts if abs(p[1]-(m*p[0]+c))<=4.0]
        ys={p[0] for p in inl}
        sc=len(ys)+0.02*sum(p[2] for p in inl)
        if len(ys)>=8 and (best is None or sc>best[0]): best=(sc,m,c,inl)
    if best:
        _,m,c,inl=best
        Y=np.array([p[0] for p in inl],dtype=float); X=np.array([p[1] for p in inl],dtype=float)
        m,c=np.polyfit(Y,X,1)
        res[i]=(float(m),float(c),len({p[0] for p in inl}))
        print(i,round(m,4),round(c,1),"rows",res[i][2],"x@520",round(m*520+c),"x@719",round(m*719+c))
    else:
        res[i]=None; print(i,"khong do duoc")
json.dump(res,open("C:/Users/dthuo/AppData/Local/Temp/claude/s/340658586316/scratchpad/mid.json","w"))
