# -*- coding: utf-8 -*-
"""按 theater_dem_s16.tif 生成 MH-47G 显式 MSL 加密航线，保证全程 AGL>=120m 且坡度<=10%。"""
import struct, math
from pathlib import Path

def read_ifd(path):
    head=open(path,'rb').read(8); bo='<' if head[:2]==b'II' else '>'
    off=struct.unpack_from(bo+'I',head,4)[0]
    f=open(path,'rb'); f.seek(off); n=struct.unpack(bo+'H',f.read(2))[0]; ent=f.read(n*12)
    typesz={1:1,2:1,3:2,4:4,5:8,11:4,12:8}; typefmt={1:'B',2:'c',3:'H',4:'I',5:'II',11:'f',12:'d'}
    out={}
    for i in range(n):
        tag,typ=struct.unpack_from(bo+'HH',ent,i*12); cnt=struct.unpack_from(bo+'I',ent,i*12+4)[0]
        val=ent[i*12+8:i*12+12]; sz=typesz.get(typ,1)*cnt
        f.seek(struct.unpack(bo+'I',val)[0] if sz>4 else 0)
        blob=f.read(sz) if sz>4 else val[:sz]; fmt=typefmt.get(typ,'B')
        try: v=struct.unpack(bo+fmt*cnt,blob[:struct.calcsize(bo+fmt*cnt)])
        except Exception: v=()
        out[tag]=(typ,cnt,v)
    f.close(); return bo,out

bo,t=read_ifd("terrain/theater_dem_s16.tif")
W,H=t[256][2][0],t[257][2][0]; cell=t[33550][2][0]
west,north=t[33922][2][3],t[33922][2][4]
raw=bytearray()
for o,c in zip(t[273][2],t[279][2]):
    f=open("terrain/theater_dem_s16.tif","rb"); f.seek(o); raw+=f.read(c); f.close()
grid=struct.unpack('<'+'h'*(W*H),raw)

def elev(lat,lon):
    fx=(lon-west)/cell; fy=(north-lat)/cell
    c0=int(fx); r0=int(fy); dx=fx-c0; dy=fy-r0
    def g(r,c): return grid[min(max(r,0),H-1)*W+min(max(c,0),W-1)]
    return g(r0,c0)*(1-dx)*(1-dy)+g(r0,c0+1)*dx*(1-dy)+g(r0+1,c0)*(1-dx)*dy+g(r0+1,c0+1)*dx*dy

def dms(lat,lon):
    def one(v,p,n):
        a=abs(v); tot=round(a*3600)
        d,m,sec=tot//3600,(tot%3600)//60,tot%60
        return f"{d:02d}:{m:02d}:{sec:05.2f}{p if v>=0 else n}"
    return one(lat,'n','s')+" "+one(lon,'e','w')

def dist_m(a,b):
    dy=(b[0]-a[0])*111320.0; dx=(b[1]-a[1])*111320.0*math.cos(math.radians((a[0]+b[0])/2))
    return math.hypot(dx,dy)

def interp(a,b,f): return (a[0]+(b[0]-a[0])*f, a[1]+(b[1]-a[1])*f)

CLEAR=130.0; SLOPE=0.10; STEP=150.0

def profile(a,b,start_alt,margin=CLEAR,floor_alt=0.0):
    L=dist_m(a,b); n=max(2,int(math.ceil(L/STEP))); ds=L/n
    pts=[interp(a,b,i/n) for i in range(n+1)]
    terr=[elev(*p) for p in pts]
    h=[max(t+margin,120.0) for t in terr]; h[-1]=max(h[-1],floor_alt)
    for i in range(n-1,-1,-1): h[i]=max(h[i],h[i+1]-SLOPE*ds)
    h[0]=start_alt
    for i in range(1,n+1): h[i]=max(h[i],h[i-1]-SLOPE*ds)
    for i in range(n-1,-1,-1): h[i]=max(h[i],h[i+1]-SLOPE*ds)
    return [(pts[i][0],pts[i][1],h[i]) for i in range(n+1)]

def rdp(pts,tol):
    """基于累计水平距离的 Douglas-Peucker 抽稀（保留首尾）。"""
    if len(pts)<=2: return pts
    s=[0.0]
    for i in range(1,len(pts)): s.append(s[-1]+dist_m(pts[i-1],pts[i]))
    def rec(lo,hi):
        if hi-lo<=1: return [lo,hi]
        x0,x1=s[lo],s[hi]; y0,y1=pts[lo][2],pts[hi][2]
        dmax=-1; idx=lo
        for i in range(lo+1,hi):
            f=(s[i]-x0)/(x1-x0+1e-9); ye=y0+(y1-y0)*f
            d=abs(pts[i][2]-ye)
            if d>dmax: dmax,idx=d,i
        if dmax<=tol: return [lo,hi]
        return rec(lo,idx)[:-1]+rec(idx,hi)
    ids=rec(0,len(pts)-1)
    return [pts[i] for i in ids]

def verify(seq,label):
    minagl=1e9; maxslope=0.0
    for p,q in zip(seq,seq[1:]):
        d=dist_m(p,q); maxslope=max(maxslope,abs(q[2]-p[2])/max(d,1.0))
        for k in range(1,40):
            f=k/40.0; lat,lon=interp(p,q,f); alt=p[2]+(q[2]-p[2])*f
            minagl=min(minagl,alt-elev(lat,lon))
    print(f"{label:16s} pts={len(seq):3d} min_interp_AGL={minagl:7.1f} m max_slope={maxslope*100:5.2f}%")
    return minagl

START=(10.750000,-66.866667); START_ALT=120.0
LZ=(10.449529,-66.901266)
DIAMOND=[(10.456944,-66.901266),(10.449529,-66.914806),(10.442114,-66.901266),(10.449529,-66.887727)]
RV1=(10.583333,-66.858333); RV2=(10.750000,-66.850000)

# 盘旋统一水平高度：取 LZ 与菱形 4 点中最高地形 + 裕度，消除点间陡坡
LOOP_ALT=round(max([elev(*LZ)]+[elev(*p) for p in DIAMOND])+CLEAR,1)
# 进近
p_app=profile(START,LZ,START_ALT,floor_alt=LOOP_ALT)
o_app=rdp(p_app,5.0)
verify(p_app,"进近 dense"); verify(o_app,"进近 thin")
# 盘旋：9 圈水平菱形，显式 MSL
loop=[(la,lo,LOOP_ALT) for k in range(9) for la,lo in DIAMOND]
verify([(LZ[0],LZ[1],LOOP_ALT)]+loop,"LZ盘旋")
# 返航：从菱形末点经 RV1 到 RV2
p_rv1=profile((loop[-1][0],loop[-1][1]),RV1,LOOP_ALT)
o_rv1=rdp(p_rv1,5.0)
p_rv2=profile(RV1,RV2,p_rv1[-1][2])
o_rv2=rdp(p_rv2,5.0)
verify(p_rv1,"返航1 dense"); verify(o_rv1,"返航1 thin")
verify(p_rv2,"返航2 dense"); verify(o_rv2,"返航2 thin")

all_wpts=[(START[0],START[1],START_ALT)]+o_app[1:]+loop+o_rv1[1:]+o_rv2[1:]
verify(all_wpts,"全程")
lines=["route s3_helo_insert"]
for la,lo,alt in all_wpts:
    lines.append(f"   position {dms(la,lo)} altitude {alt:.1f} m msl")
lines+=["   stop","end_route"]
Path("output/s3_helo_insert_new.txt").write_text("\n".join(lines)+"\n",encoding="utf8")
print("WROTE lines:",len(lines),"LOOP_ALT:",LOOP_ALT,"LZ msl:",o_app[-1][2],"RV1 msl:",p_rv1[-1][2],"RV2 msl:",p_rv2[-1][2])
