"""위도·경도 → 제주 행정 읍면동 판정.

행정동 경계는 vuski/admdongkor 공개 GeoJSON(행정안전부 행정동 경계)을 쓴다.
처음 실행할 때 전국 파일을 내려받아 제주 43개 읍면동만 data/geo/ 에 저장한다
(data/ 는 .gitignore 대상이라 GitHub에는 올라가지 않음).

shapely 없이 numpy 만으로 계산한다 (팀원이 추가로 설치할 것이 없도록).
"""
import json
import os
import urllib.request

import numpy as np
import pandas as pd

BOUNDARY_VERSION = "ver20261001"
BOUNDARY_URL = ("https://raw.githubusercontent.com/vuski/admdongkor/master/"
                f"{BOUNDARY_VERSION}/HangJeongDong_{BOUNDARY_VERSION}.geojson")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # 저장소 최상위
GEO_DIR = os.path.join(ROOT, "data", "geo")
JEJU_FILE = f"{GEO_DIR}/jeju_admdong_{BOUNDARY_VERSION}.geojson"

# 경도·위도(도) → 제주 위도(33.4°) 부근의 미터. 몇 km 범위의 거리 비교에는 충분히 정확하다.
M_PER_DEG_LAT = 110_950
M_PER_DEG_LON = 111_320 * np.cos(np.radians(33.4))


def _ensure_boundaries():
    if os.path.exists(JEJU_FILE):
        return
    os.makedirs(GEO_DIR, exist_ok=True)
    print(f"행정동 경계 내려받는 중... ({BOUNDARY_URL})")
    with urllib.request.urlopen(BOUNDARY_URL, timeout=120) as r:
        full = json.load(r)
    jeju = [f for f in full["features"] if f["properties"]["sidonm"] == "제주특별자치도"]
    assert len(jeju) == 43, f"제주 읍면동 수가 43이 아님: {len(jeju)}"
    with open(JEJU_FILE, "w", encoding="utf-8") as f:
        json.dump({"type": "FeatureCollection", "features": jeju}, f, ensure_ascii=False)


def load_regions():
    """[(시, 읍면동, 행정동코드, [ring(N×2 배열: 경도, 위도), ...]), ...]"""
    _ensure_boundaries()
    with open(JEJU_FILE, encoding="utf-8") as f:
        feats = json.load(f)["features"]
    regions = []
    for f in feats:
        p = f["properties"]
        _, city, name = p["adm_nm"].split()
        geom = f["geometry"]
        polys = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
        rings = [np.asarray(ring, dtype=float) for poly in polys for ring in poly]
        regions.append((city, name, p["adm_cd2"], rings))
    return regions


def _inside(px, py, rings):
    """짝-홀 규칙으로 점이 다각형(구멍 포함) 안에 있는지. px, py: (P,) 배열"""
    inside = np.zeros(len(px), dtype=bool)
    for ring in rings:
        x1, y1 = ring[:-1, 0], ring[:-1, 1]
        x2, y2 = ring[1:, 0], ring[1:, 1]
        crosses = (y1[None, :] > py[:, None]) != (y2[None, :] > py[:, None])
        with np.errstate(divide="ignore", invalid="ignore"):
            x_at = x1[None, :] + (py[:, None] - y1[None, :]) * (x2 - x1)[None, :] / (y2 - y1)[None, :]
        inside ^= (crosses & (px[:, None] < x_at)).sum(axis=1) % 2 == 1
    return inside


def _distance_m(px, py, rings):
    """점에서 다각형 경계까지 가장 가까운 거리 (m)"""
    best = np.full(len(px), np.inf)
    X, Y = px * M_PER_DEG_LON, py * M_PER_DEG_LAT
    for ring in rings:
        ax, ay = ring[:-1, 0] * M_PER_DEG_LON, ring[:-1, 1] * M_PER_DEG_LAT
        bx, by = ring[1:, 0] * M_PER_DEG_LON, ring[1:, 1] * M_PER_DEG_LAT
        dx, dy = bx - ax, by - ay
        seg2 = np.where(dx * dx + dy * dy == 0, 1, dx * dx + dy * dy)
        t = np.clip(((X[:, None] - ax) * dx + (Y[:, None] - ay) * dy) / seg2, 0, 1)
        d = np.hypot(X[:, None] - (ax + t * dx), Y[:, None] - (ay + t * dy)).min(axis=1)
        best = np.minimum(best, d)
    return best


def assign_region(lat, lon, max_dist_m=1000):
    """위도·경도 → 행정시·읍면동.

    - 경계 안에 있으면 그 읍면동 (판정방법 '경계 안')
    - 바다 등 경계 밖이면 가장 가까운 읍면동. 단 max_dist_m 이내일 때만 ('가장 가까운 경계')
      해안의 해수욕장·포구는 경계선이 단순화되어 살짝 밖으로 찍히는 경우가 많다.
    - 그보다 멀면 빈칸
    """
    lat = np.asarray(lat, dtype=float)
    lon = np.asarray(lon, dtype=float)
    regions = load_regions()
    city = np.full(len(lat), None, dtype=object)
    name = np.full(len(lat), None, dtype=object)
    code = np.full(len(lat), None, dtype=object)
    method = np.full(len(lat), None, dtype=object)
    dist = np.full(len(lat), np.nan)

    for c, n, cd, rings in regions:
        allpts = np.vstack(rings)
        (xmin, ymin), (xmax, ymax) = allpts.min(axis=0), allpts.max(axis=0)
        cand = np.where((name == None) & (lon >= xmin) & (lon <= xmax) & (lat >= ymin) & (lat <= ymax))[0]  # noqa: E711
        if len(cand) == 0:
            continue
        hit = cand[_inside(lon[cand], lat[cand], rings)]
        city[hit], name[hit], code[hit], method[hit], dist[hit] = c, n, cd, "경계 안", 0.0

    out = np.where(name == None)[0]  # noqa: E711
    if len(out):
        dmat = np.column_stack([_distance_m(lon[out], lat[out], rings) for _, _, _, rings in regions])
        nearest, nd = dmat.argmin(axis=1), dmat.min(axis=1)
        dist[out] = nd.round()
        ok = nd <= max_dist_m
        for i, j in zip(out[ok], nearest[ok]):
            city[i], name[i], code[i], _ = regions[j]
            method[i] = "가장 가까운 경계"

    return pd.DataFrame({"행정시": city, "읍면동": name, "행정동코드": code,
                         "읍면동_판정": method, "경계거리_m": dist})
