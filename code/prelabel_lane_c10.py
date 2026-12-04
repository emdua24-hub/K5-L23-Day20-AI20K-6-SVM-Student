"""Pre-label vach ke duong cho clip c10 (P5).

Khong dung model hoc sau. Vach son sang hon mat duong xung quanh, nen:
  1. voi moi hang pixel trong vung duong (y 512..719), lay do sang tru di
     trung binh truot cua 53 pixel ben canh  -> dinh sang = ung vien vach;
  2. RANSAC: lay ngau nhien 2 dinh o hai hang cach nhau >= 40 px, dung duong
     thang qua chung, dem so hang co dinh nam trong +-4 px;
  3. giu duong co >= 18 hang, binh phuong toi thieu lai tren cac diem trong.

Ket qua la tham so (m, c) cua x = m*y + c cho moi frame. Buoc ghi XML lam muot
m va c bang trung binh truot 9 frame de khong vi pham QCV-23 (nhay > 10 px).
Nguoi gan van phai kiem va sua lai tung frame trong CVAT.
"""
import numpy as np, json, itertools, random
from PIL import Image
random.seed(0)

Y0,Y1 = 512, 719
ROWS = list(range(Y0,Y1+1,3))

def row_peaks(g, y, w=26, thr=6.0, xmin=120):
    row = g[y]
    k = np.ones(2*w+1)/(2*w+1)
    bg = np.convolve(np.pad(row,(w,w),mode='edge'), k, mode='valid')
    d = row - bg
    out=[]
    for x in range(xmin+3, len(d)-3):
        if d[x]>thr and d[x]>=d[x-1] and d[x]>=d[x+1]:
            if out and x-out[-1][0]<=6:
                if d[x]>out[-1][1]: out[-1]=(x,float(d[x]))
            else: out.append((x,float(d[x])))
    return out

def fit_lines(pts, nlines=3, tol=4.0, min_rows=18):
    """pts: list of (y,x,strength). returns list of (slope,intercept,inliers)"""
    res=[]
    pool=list(pts)
    for _ in range(nlines):
        best=None
        if len(pool)<2: break
        for _ in range(3000):
            a,b = random.sample(pool,2)
            if abs(a[0]-b[0])<40: continue
            m=(b[1]-a[1])/(b[0]-a[0])
            if abs(m)>6: continue
            c=a[1]-m*a[0]
            inl=[p for p in pool if abs(p[1]-(m*p[0]+c))<=tol]
            ys={p[0] for p in inl}
            score=len(ys)+0.01*sum(p[2] for p in inl)
            if len(ys)>=min_rows and (best is None or score>best[0]):
                best=(score,m,c,inl)
        if best is None: break
        _,m,c,inl = best
        Y=np.array([p[0] for p in inl]); X=np.array([p[1] for p in inl])
        A=np.vstack([Y,np.ones(len(Y))]).T
        m,c = np.linalg.lstsq(A,X,rcond=None)[0]
        res.append((float(m),float(c),sorted({p[0] for p in inl})))
        keep=set(id(p) for p in inl)
        pool=[p for p in pool if id(p) not in keep]
    return res

out={}
for i in range(1,21):
    g=np.asarray(Image.open(f"frames/c10/c10_{i:03d}.jpg").convert("L"),dtype=np.float32)
    pts=[]
    for y in ROWS:
        for x,s in row_peaks(g,y):
            pts.append((y,x,s))
    lines=fit_lines(pts)
    out[i]=[{"m":round(m,4),"c":round(c,1),"y0":ys[0],"y1":ys[-1],"n":len(ys),
             "x_at_720":round(m*720+c,1),"x_at_520":round(m*520+c,1)} for m,c,ys in lines]
    print(i, [(round(l['x_at_720']),round(l['x_at_520']),l['n']) for l in out[i]])
json.dump(out,open("C:/Users/dthuo/AppData/Local/Temp/claude/s/340658586316/scratchpad/lanes.json","w"),indent=0)
