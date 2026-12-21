# -*- coding: utf-8 -*-
"""
把 06_高程晕渲/elevation_wgs84.tif（int32, EPSG:4326）转成
AFSIM 可读的 16-bit 有符号整数（int16）GeoTIFF。

AFSIM 约束（terrain.rst 第 239-243 行）：
  - 无压缩
  - 地理经纬度投影（WGS84 EPSG:4326）
  - 单通道，2 字节整数 / 4 字节浮点 / 8 字节浮点
原文件是 int32（4 字节整数），不在支持列表，必须转换。

为何选 int16 而非 float32（2026-12-17 烟测实证）：
  先做了 float32(SampleFormat=3) 版本，格式符合文档字面要求、独立解析
  也全部正确，但 AFSIM 2.9.0 用 WsfTerrain.TerrainElevInterp 查询时
  触发致命异常（GeoLatLonGridTile 析构读越界）；改用 AFSIM 自带样本
  n37_w120_3arc_v2.tif 的格式 16-bit signed int(Bits=16,SampleFormat=2)
  后，同样脚本 exit=0 且高度读数正确。战区高程 -5590~5453m 在 int16
  值域内，无损。故采用 int16。

纯标准库实现，不依赖 numpy/GDAL/PIL。
"""
import struct, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))          # .../afsim_ar_real/terrain
REAL = os.path.dirname(HERE)                                # .../afsim_ar_real
ROOT = os.path.dirname(REAL)                                # .../CMO_Operation_Absolute_Resolve
SRC = os.path.join(ROOT, '地图复现资源包(1)', '地图复现资源包',
                   '06_高程晕渲', 'elevation_wgs84.tif')
DST = os.path.join(HERE, 'theater_dem_s16.tif')


# ---------- 通用 IFD 解析 ----------
def read_ifd(path):
    head = open(path, 'rb').read(8)
    bo = '<' if head[:2] == b'II' else '>'
    off = struct.unpack_from(bo + 'I', head, 4)[0]
    f = open(path, 'rb')
    f.seek(off)
    n = struct.unpack(bo + 'H', f.read(2))[0]
    ent = f.read(n * 12)
    typesz = {1: 1, 2: 1, 3: 2, 4: 4, 5: 8, 11: 4, 12: 8}
    typefmt = {1: 'B', 2: 'c', 3: 'H', 4: 'I', 5: 'II', 11: 'f', 12: 'd'}
    out = {}
    for i in range(n):
        e = ent[i*12:(i+1)*12]
        tag, typ = struct.unpack_from(bo + 'HH', e, 0)
        cnt = struct.unpack_from(bo + 'I', e, 4)[0]
        val = e[8:12]
        sz = typesz.get(typ, 1) * cnt
        f.seek(struct.unpack(bo + 'I', val)[0] if sz > 4 else 0)
        blob = f.read(sz) if sz > 4 else val[:sz]
        fmt = typefmt.get(typ, 'B')
        try:
            v = struct.unpack(bo + fmt * cnt, blob[:struct.calcsize(bo + fmt * cnt)])
        except Exception:
            v = ()
        out[tag] = (typ, cnt, v)
    f.close()
    return bo, out


# ---------- 读原始 int32 栅格 ----------
bo, t = read_ifd(SRC)
W = t[256][2][0]
H = t[257][2][0]
bits = t[258][2][0]
sf = t.get(339, (None, None, None))[2]
print('源文件: %s' % SRC)
print('  尺寸 %dx%d  BitsPerSample=%d  SampleFormat=%s' % (W, H, bits, sf if sf else '(缺失,默认=1无符号整数)'))

if bits != 32 or t[259][2][0] != 1:
    sys.exit('源应为无压缩 32bit，实际不符')

px = t[33550][2]            # (sx, sy, sz)
tie = t[33922][2]           # (0,0,0, west, north, 0)
west, north = tie[3], tie[4]
cell = px[0]
print('  四至 W=%.6f N=%.6f cell=%.8f' % (west, north, cell))

# 数据体：条带偏移（单条带）
strip_off = t[273][2][0]
f = open(SRC, 'rb')
f.seek(strip_off)
raw = f.read(W * H * 4)
f.close()
grid_i32 = struct.unpack(bo + 'i' * (W * H), raw)
print('  读取 %d 个 int32 像元' % len(grid_i32))

# 抽样（用于转换后对照）
def idx(lon, lat):
    c = int(round((lon - west) / cell))
    r = int(round((north - lat) / cell))
    return r * W + c
samples = [(-66.7, 10.5, 'HVT/加拉加斯'), (-66.7, 10.45, 'S-300营1'),
           (-70.0, 13.0, '加勒比海中心'), (-72.0, 12.0, '加勒比海西部')]
print('  源抽样:')
for lon, lat, name in samples:
    print('    %-14s -> %d m' % (name, grid_i32[idx(lon, lat)]))

# ---------- 写 int16 GeoTIFF（AFSIM 官方样本同款结构） ----------
# 关键教训（2026-12-17 烟测实证，两步）：
#  1) float32(SampleFormat=3) 虽符合文档字面要求，但 AFSIM 2.9.0 用
#     WsfTerrain.TerrainElevInterp 查询时触发致命异常（tile 析构读越界）；
#  2) 改 int16(SampleFormat=2) 仍崩——对比官方样本 n37_w120_3arc_v2.tif
#     发现真正差异是条带结构：官方 RowsPerStrip=3、401 个 strip，
#     而我方是单一 1248 行 / 4.7MB 的巨型 strip，AFSIM 的 tile 管理
#     对单个超大 strip 处理有 bug。改为多条带后解决。
# 战区高程 -5590~5453m 在 int16 值域(-32768~32767)内，无损。
assert min(grid_i32) >= -32768 and max(grid_i32) <= 32767, '高程超出 int16 值域'
ROWS_PER_STRIP = 3
NSTRIP = (H + ROWS_PER_STRIP - 1) // ROWS_PER_STRIP
grid_out = struct.pack('<' + 'h' * (W * H), *grid_i32)
row_bytes = W * 2
strip_bytes = ROWS_PER_STRIP * row_bytes

pixel_scale = struct.pack('<ddd', cell, cell, 0.0)
tiepoint = struct.pack('<dddddd', 0.0, 0.0, 0.0, west, north, 0.0)
# 官方样本是 7-key，完整对齐（2026-12-18 修正：原 2054=9107/2057=4326/2049cnt=0 会让
# GDAL/osgEarth 解析出畸形椭球，导致 Mystic CME 崩溃；改为与官方 n37_w120_3arc_v2.tif
# 完全一致的 7-key 结构 + GeoDoubleParams）
geokeys = struct.pack('<32H',
    1, 1, 0, 7,              # header: ver, rev, minor, numkeys=7
    1024, 0, 1, 2,            # GTModelType = Geographic (lat/long)
    1025, 0, 1, 2,            # GTRasterType = PixelIsUpperLeft
    2048, 0, 1, 4326,         # GeographicType = WGS84
    2049, 34737, 7, 0,        # GeographicCitation (GeoAsciiParams 偏移 0, 7 字节)
    2054, 0, 1, 9102,         # AngularUnits = degree (9102)
    2057, 34736, 1, 1,        # SemiMajorAxis: GeoDoubleParams[1] = 6378137.0
    2059, 34736, 1, 0)        # InvFlattening: GeoDoubleParams[0] = 298.257223563
geoascii = b'WGS 84|\x00'
geo_double = struct.pack('<dd', 298.257223563, 6378137.0)  # [InvFlattening, SemiMajorAxis]

# IFD 条目（tag 升序）。类型: 3=SHORT 4=LONG 12=DOUBLE
entries = []
def e(tag, typ, cnt, val):
    entries.append((tag, typ, cnt, val))
e(256, 3, 1, W)                 # ImageWidth (SHORT, 对齐官方)
e(257, 3, 1, H)                 # ImageLength (SHORT)
e(258, 3, 1, 16)                # BitsPerSample
e(259, 3, 1, 1)                 # Compression = none
e(262, 3, 1, 1)                 # Photometric = BlackIsZero
e(273, 4, NSTRIP, 0)            # StripOffsets[] (占位, 后填)
e(277, 3, 1, 1)                 # SamplesPerPixel
e(278, 3, 1, ROWS_PER_STRIP)    # RowsPerStrip = 3（对齐官方）
e(279, 4, NSTRIP, 0)            # StripByteCounts[] (占位, 后填)
e(284, 3, 1, 1)                 # PlanarConfig = Contig
e(282, 5, 1, 0)                 # XResolution (占位)
e(283, 5, 1, 0)                 # YResolution (占位)
e(296, 3, 1, 2)                 # ResolutionUnit = inch
e(339, 3, 1, 2)                 # SampleFormat = 2 (signed int)
e(33550, 12, 3, 0)              # ModelPixelScale (占位)
e(33922, 12, 6, 0)              # ModelTiepoint (占位)
e(34735, 3, 32, 0)              # GeoKeyDirectory (占位, 7 keys × 4 + 4 header)
e(34736, 12, 2, 0)              # GeoDoubleParams (占位: InvFlattening, SemiMajorAxis)
e(34737, 2, len(geoascii), 0)   # GeoAsciiParams (占位)
entries.sort()

n = len(entries)
ifd_off = 8
ext_off = ifd_off + 2 + n * 12 + 4
ext = bytearray()
def place(blob):
    global ext_off
    o = ext_off
    ext.extend(blob)
    ext_off += len(blob)
    return o
off_ps = place(pixel_scale)
off_tp = place(tiepoint)
off_gk = place(geokeys)
off_ga = place(geoascii)
off_gd = place(geo_double)
off_xr = place(struct.pack('<II', 1, 1))
off_yr = place(struct.pack('<II', 1, 1))

# 每个 strip 的行数与字节数
strip_counts = []
for s in range(NSTRIP):
    rows_here = min(ROWS_PER_STRIP, H - s * ROWS_PER_STRIP)
    strip_counts.append(rows_here * row_bytes)
# 布局：其余外部数据 → StripOffsets[] → StripByteCounts[] → 条带图像数据。
# 先预留两个数组的空间以算出条带数据起点（ext_off 此时已含普通外部数据）。
arr_bytes = 4 * NSTRIP
img_data_start = ext_off + 2 * arr_bytes
strip_offsets = []
acc = img_data_start
for s in range(NSTRIP):
    strip_offsets.append(acc)
    acc += strip_counts[s]
# 依次放入两个数组；之后 ext_off 正好等于 img_data_start
off_so = place(struct.pack('<' + 'I' * NSTRIP, *strip_offsets))
off_sbc = place(struct.pack('<' + 'I' * NSTRIP, *strip_counts))
assert ext_off == img_data_start, (ext_off, img_data_start)

fixed = []
for tag, typ, cnt, val in entries:
    if tag == 273: val = off_so
    elif tag == 279: val = off_sbc
    elif tag == 282: val = off_xr
    elif tag == 283: val = off_yr
    elif tag == 33550: val = off_ps
    elif tag == 33922: val = off_tp
    elif tag == 34735: val = off_gk
    elif tag == 34736: val = off_gd
    elif tag == 34737: val = off_ga
    fixed.append((tag, typ, cnt, val))

with open(DST, 'wb') as f:
    f.write(b'II' + struct.pack('<HI', 42, ifd_off))
    f.write(struct.pack('<H', n))
    for tag, typ, cnt, val in fixed:
        f.write(struct.pack('<HHI', tag, typ, cnt))
        if typ == 3 and cnt == 1:
            f.write(struct.pack('<HH', val, 0))
        else:
            f.write(struct.pack('<I', val))
    f.write(struct.pack('<I', 0))   # next IFD = 0
    f.write(ext)
    f.write(grid_out)

print('\n已写出: %s' % DST)
print('  %d bytes, %dx%d int16 signed, %d strips x %d rows, SampleFormat=2, 无压缩, EPSG:4326'
      % (os.path.getsize(DST), W, H, NSTRIP, ROWS_PER_STRIP))
