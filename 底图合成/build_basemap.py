# -*- coding: utf-8 -*-
"""
《绝对决心》战区底图合成：把 CMO 原始 GIS 素材合成为带地理四至的底图影像。
视觉层，不触碰 AFSIM 四格计分基线。

输入（来自 ../地图复现资源包(1)/地图复现资源包/）：
  - 02_地表覆盖/*.tif        MODIS MCD12Q1 IGBP 分类栅格（PN+RQ 四块）
  - 03_国界矢量/world_borders.*  全球国界海岸线（WGS84）
  - 06_高程晕渲/hillshade_z2.png  CMO 原生高程晕渲（纯灰度，海面白）
    注：由 01_高程数据/w100n40.bgd 经 int32 解码导出；网格 1908x1248 /
    0.008333°，与本脚本 0.008° 网格不同，须先按经纬度重采样再叠加
输出（本目录）：
  - theater_basemap.png/.jpg  战区底图（WGS84 经纬度四至）
  - theater_basemap.earth     osgEarth 地图配置（供 Mystic 加载）

配色基于 CMO 实际渲染瓦片采样（05_渲染配方/配色样本瓦片），为近似还原。
运行：用带 numpy/PIL 的解释器
  C:/Users/Catherine/.workbuddy/binaries/python/envs/default/Scripts/python.exe build_basemap.py
"""
import os, struct, math, glob
import numpy as np
from PIL import Image, ImageDraw

PKG = r"E:/AFSIM/CMO_Operation_Absolute_Resolve/地图复现资源包(1)/地图复现资源包"
OUT = r"E:/AFSIM/CMO_Operation_Absolute_Resolve/底图合成"

# 战区范围（与想定参考点包围盒一致，略留余量）
LON_MIN, LON_MAX = -77.5, -61.6
LAT_MIN, LAT_MAX = 7.98, 18.26
# 输出分辨率：约 0.008° ≈ 0.9km，约 2000x1300
PX = 0.008
W = int(round((LON_MAX - LON_MIN) / PX))
H = int(round((LAT_MAX - LAT_MIN) / PX))

# IGBP 17 类 -> CMO 近似配色（RGB）。基于样本瓦片主色：
#   浅褐裸土 #f0c8a0 / 黄褐草原 #d0c000 / 深绿森林 #007800 / 亮绿 #00f000
#   棕 #804408 / 白水体 #ffffff / 蓝湿地 #0078f0 / 红城市点 #f810f8
IGBP_COLORS = {
    0:  (150, 190, 215),  # Water -> 柔和海蓝（CMO 原版为白，此处为可读性微调）
    1:  (0, 120, 0),      # Evergreen Needleleaf Forest
    2:  (0, 130, 0),      # Evergreen Broadleaf Forest
    3:  (0, 160, 0),      # Deciduous Needleleaf Forest
    4:  (0, 175, 0),      # Deciduous Broadleaf Forest
    5:  (0, 145, 0),      # Mixed Forest
    6:  (170, 160, 40),   # Closed Shrublands
    7:  (208, 192, 0),    # Open Shrublands -> CMO 黄褐 #d0c000
    8:  (176, 176, 60),   # Woody Savannas
    9:  (200, 190, 70),   # Savannas
    10: (216, 200, 90),   # Grasslands
    11: (0, 120, 240),    # Permanent Wetlands -> 蓝 #0078f0
    12: (224, 196, 96),   # Croplands
    13: (240, 40, 40),    # Urban / Built Up -> 红
    14: (208, 176, 80),   # Cropland/Natural Mosaic
    15: (255, 255, 255),  # Snow / Ice
    16: (240, 200, 160),  # Barren / Sparsely Vegetated -> CMO 主底 #f0c8a0
}

# ---------- GeoTIFF 最小解析 ----------
def read_tags(path):
    with open(path, 'rb') as f:
        head = f.read(8)
    bo = '<' if head[:2] == b'II' else '>'
    off = struct.unpack_from(bo + 'I', head, 4)[0]
    with open(path, 'rb') as f:
        f.seek(off); n = struct.unpack(bo + 'H', f.read(2))[0]
        entries = f.read(n * 12)
    typesz = {1:1, 2:1, 3:2, 4:4, 5:8, 11:4, 12:8}
    fmt = {1:'B', 2:'c', 3:'H', 4:'I', 5:'II', 11:'f', 12:'d'}
    out = {}
    for i in range(n):
        e = entries[i*12:(i+1)*12]
        tag, typ = struct.unpack_from(bo + 'HH', e, 0)
        cnt = struct.unpack_from(bo + 'I', e, 4)[0]
        val = e[8:12]
        sz = typesz.get(typ,1) * cnt
        if sz > 4:
            with open(path, 'rb') as f:
                f.seek(struct.unpack(bo + 'I', val)[0]); blob = f.read(sz)
        else:
            blob = val[:sz]
        f_ = fmt.get(typ, 'B')
        try:
            vals = struct.unpack(bo + f_ * cnt, blob[:struct.calcsize(bo + f_ * cnt)])
        except Exception:
            vals = ()
        out[tag] = (typ, cnt, vals, bo)
    return out

def tif_meta(path):
    t = read_tags(path)
    ps = t[33550][2]          # PixelScale x,y
    tp = t[33922][2]          # TiePoint (col,row,x,y) -> x=lon0, y=lat_north
    w = t[256][2][0]; h = t[257][2][0]
    so = t[273][2]            # StripOffsets
    bc = t[279][2]            # StripByteCounts
    return dict(lon0=tp[3], lat_n=tp[4], dx=ps[0], dy=ps[1], w=w, h=h, so=so, bc=bc)

def load_igbp_grid():
    """拼四块 tif -> (H,W) IGBP int8 网格，落在战区 bbox"""
    files = sorted(glob.glob(os.path.join(PKG, '02_地表覆盖', '*.tif')))
    metas = [(f, tif_meta(f)) for f in files]
    meta_list = [m for _, m in metas]
    # 战区地理网格（每像元中心的 lon/lat）
    lons = LON_MIN + (np.arange(W) + 0.5) * PX
    lats = LAT_MAX - (np.arange(H) + 0.5) * PX
    grid = np.zeros((H, W), dtype=np.int8)
    hit = np.zeros((H, W), dtype=bool)
    for path, m in metas:
        # 该 tif 的地理范围
        lon_lo, lon_hi = m['lon0'], m['lon0'] + m['dx'] * m['w']
        lat_hi, lat_north = m['lat_n'] - m['dy'] * m['h'], m['lat_n']
        # 战区与 tif 交集
        x0 = max(0, int(math.ceil((lon_lo - LON_MIN) / PX)))
        x1 = min(W, int(math.floor((lon_hi - LON_MIN) / PX)))
        y0 = max(0, int(math.ceil((LAT_MAX - lat_north) / PX)))
        y1 = min(H, int(math.floor((LAT_MAX - lat_hi) / PX)))
        if x1 <= x0 or y1 <= y0:
            continue
        # 直接读整块 tif 的全部条带拼成 (h,w)
        raw = np.empty((m['h'], m['w']), dtype=np.uint8)
        pos = 0
        for so, cnt in zip(m['so'], m['bc']):
            with open(path, 'rb') as f:
                f.seek(so); buf = f.read(cnt)
            raw.flat[pos:pos+cnt] = np.frombuffer(buf, dtype=np.uint8)
            pos += cnt
        # 采样到战区子网格
        gx = np.clip(((lons[x0:x1] - m['lon0']) / m['dx']).astype(int), 0, m['w']-1)
        gy = np.clip(((m['lat_n'] - lats[y0:y1]) / m['dy']).astype(int), 0, m['h']-1)
        sub = raw[np.ix_(gy, gx)]
        grid[y0:y1, x0:x1] = sub
        hit[y0:y1, x0:x1] = True
    # 修补分幅接缝：分幅交界处浮点取整可能漏 1~2 列/行，用左邻像元填充
    for x in range(1, W):
        col_gap = (~hit[:, x]) & hit[:, x-1]
        grid[col_gap, x] = grid[col_gap, x-1]
        hit[col_gap, x] = True
    for y in range(1, H):
        row_gap = (~hit[y, :]) & hit[y-1, :]
        grid[y, row_gap] = grid[y-1, row_gap]
        hit[y, row_gap] = True
    return grid, hit

def render_landcover(grid, hit):
    arr = np.zeros((H, W, 3), dtype=np.uint8)
    arr[:] = (40, 50, 60)  # 无数据底色
    lut = np.zeros((256, 3), dtype=np.uint8)
    for k, c in IGBP_COLORS.items():
        lut[k] = c
    lut[17:] = (40, 50, 60)
    arr = lut[grid.astype(int)]
    arr[~hit] = (40, 50, 60)
    return Image.fromarray(arr, 'RGB')

# ---------- 高程晕渲：按经纬度重采样到我方网格 ----------
HS_PNG = os.path.join(PKG, '06_高程晕渲', 'hillshade_z2.png')  # z=2 推荐档
HS_WEST, HS_NORTH = -77.5, 18.3
HS_CELL = 1.0/120.0  # 0.008333°

def render_hillshade():
    """把 1908x1248 的晕渲灰度图按经纬度重采样到 (H,W) 我方网格，返回 PIL L。"""
    src = np.asarray(Image.open(HS_PNG).convert('L'), dtype=np.uint8)  # (1248,1908)
    sh, sw = src.shape
    # 我方每个像元中心的经纬度
    lons = LON_MIN + (np.arange(W) + 0.5) * PX
    lats = LAT_MAX - (np.arange(H) + 0.5) * PX
    # 换算到晕渲图的浮点列/行（最近邻）
    sc = np.clip(((lons - HS_WEST) / HS_CELL - 0.5).astype(int), 0, sw-1)
    sr = np.clip(((HS_NORTH - lats) / HS_CELL - 0.5).astype(int), 0, sh-1)
    grid = src[np.ix_(sr, sc)]
    return Image.fromarray(grid, 'L')

def apply_hillshade(color_img, shade_img, strength=1.0):
    """Multiply 正片叠底：海面晕渲=255 不改变原色，陆地按明暗压暗。
    strength<1 可减弱晕渲强度。"""
    c = np.asarray(color_img, dtype=np.float32)
    s = np.asarray(shade_img, dtype=np.float32)
    if strength < 1.0:
        s = 255.0 - (255.0 - s) * strength
    out = np.clip(c * (s/255.0)[..., None], 0, 255).astype(np.uint8)
    return Image.fromarray(out, 'RGB')

# ---------- Shapefile 最小解析（仅 polygon 线） ----------
def read_shp_polylines(base):
    """读 .shp 的 polygon/polyline 记录，返回 [( [(lon,lat)...], ) ...]（战区裁剪在绘制时做）"""
    shp = base + '.shp'
    with open(shp, 'rb') as f:
        hdr = f.read(100)
        shp_type = struct.unpack_from('<i', hdr, 32)[0]
        recs = []
        while True:
            rh = f.read(8)
            if len(rh) < 8: break
            _, clen = struct.unpack('>ii', rh)
            body = f.read(clen * 2)
            if len(body) < 4: break
            stype = struct.unpack_from('<i', body, 0)[0]
            if stype in (3, 5):  # POLYGON / POLYLINE
                nparts, npts = struct.unpack_from('<ii', body, 36)
                parts = struct.unpack_from('<' + 'i'*nparts, body, 44)
                pts_off = 44 + nparts*4
                xy = struct.unpack_from('<' + 'd'*(2*npts), body, pts_off)
                points = [(xy[2*i], xy[2*i+1]) for i in range(npts)]
                # 拆成各 part
                for pi, start in enumerate(parts):
                    end = parts[pi+1] if pi+1 < len(parts) else npts
                    if end - start >= 2:
                        recs.append(points[start:end])
    return recs

def ll2px(lon, lat):
    x = int(round((lon - LON_MIN) / PX))
    y = int(round((LAT_MAX - lat) / PX))
    return x, y

def draw_borders(img):
    """只画两端都落在战区扩张框内的线段，避免跨洲记录首尾相连产生横贯直线。"""
    d = ImageDraw.Draw(img)
    base = os.path.join(PKG, '03_国界矢量', 'world_borders')
    lines = read_shp_polylines(base)
    drawn = 0
    # 扩张框（像素），约 2° 余量
    MX, MY = int(2/PX), int(2/PX)
    for pts in lines:
        px = [ll2px(lon, lat) for lon, lat in pts]
        for (x1, y1), (x2, y2) in zip(px, px[1:]):
            # 跳过越界跨洲的跳变段：两端都须在扩张框内
            if not (-MX <= x1 <= W+MX and -MY <= y1 <= H+MY and
                    -MX <= x2 <= W+MX and -MY <= y2 <= H+MY):
                continue
            # 跳过超长直线（疑似经纬线/南极基线瑕疵）
            if abs(x1-x2) > 300 or abs(y1-y2) > 300:
                continue
            d.line([(x1,y1),(x2,y2)], fill=(35, 35, 40), width=1)
            drawn += 1
    return drawn

# ---------- 主流程 ----------
def main():
    os.makedirs(OUT, exist_ok=True)
    print(f'战区网格: {W}x{H}  bbox lon[{LON_MIN},{LON_MAX}] lat[{LAT_MIN},{LAT_MAX}]')
    print('读取地表覆盖 tif ...')
    grid, hit = load_igbp_grid()
    print(f'  有效覆盖像元: {hit.mean()*100:.1f}%')
    img = render_landcover(grid, hit)
    if os.path.exists(HS_PNG):
        print('叠加高程晕渲（重采样到我方网格，Multiply）...')
        shade = render_hillshade()
        img = apply_hillshade(img, shade, strength=1.0)
    else:
        print(f'警告：未找到晕渲图 {HS_PNG}，底图不含起伏')
    print('叠加国界海岸线 ...')
    n = draw_borders(img)
    print(f'  绘制线条: {n}')
    png = os.path.join(OUT, 'theater_basemap.png')
    jpg = os.path.join(OUT, 'theater_basemap.jpg')
    img.save(png)
    img.save(jpg, quality=92)
    print(f'输出: {png} / {jpg}')
    # 写 .earth
    earth = f'''# 《绝对决心》战区底图 - osgEarth 配置（视觉层，近似还原 CMO 观感）
# 坐标系 WGS84 经纬度；影像为资源包地表覆盖着色 + 国界矢量合成
<map name="absolute_resolve" type="geocentric" version="2">
  <image name="theater" driver="osg">
     <url>theater_basemap.jpg</url>
     <profile>
        <srs>+proj=latlong +ellps=WGS84 +datum=WGS84</srs>
        <xmin>{LON_MIN}</xmin>
        <xmax>{LON_MAX}</xmax>
        <ymin>{LAT_MIN}</ymin>
        <ymax>{LAT_MAX}</ymax>
     </profile>
  </image>
</map>
'''
    ep = os.path.join(OUT, 'theater_basemap.earth')
    with open(ep, 'w', encoding='utf-8') as f:
        f.write(earth)
    print(f'输出: {ep}')

if __name__ == '__main__':
    main()
