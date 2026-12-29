"""EPSG:5174(보정된 중부원점 TM, Bessel 1841) → WGS84 위경도 변환과 평면 거리. 표준 라이브러리만 쓴다.

1. 횡단 메르카토르 역변환(Snyder 1987, 식 8-17~8-25)으로 Bessel 위경도를 구한다.
2. EPSG:5174의 7매개변수(+towgs84=-115.80,474.99,674.11,1.16,-2.31,-1.63,6.43, 위치벡터 방식)로 WGS84로 옮긴다.
"""
import math

LAT0, LON0 = math.radians(38), math.radians(127.0028902777778)
X0, Y0 = 200000.0, 500000.0
BESSEL = (6377397.155, 1 / 299.1528128)
WGS84 = (6378137.0, 1 / 298.257223563)
SHIFT = (-115.80, 474.99, 674.11)
ROTATION = tuple(math.radians(s / 3600) for s in (1.16, -2.31, -1.63))
SCALE = 1 + 6.43e-6


def meridian(lat, a, e2):
    return a * ((1 - e2 / 4 - 3 * e2**2 / 64 - 5 * e2**3 / 256) * lat
                - (3 * e2 / 8 + 3 * e2**2 / 32 + 45 * e2**3 / 1024) * math.sin(2 * lat)
                + (15 * e2**2 / 256 + 45 * e2**3 / 1024) * math.sin(4 * lat)
                - (35 * e2**3 / 3072) * math.sin(6 * lat))


def tm_to_bessel(x, y):
    a, f = BESSEL
    e2 = f * (2 - f)
    ep2 = e2 / (1 - e2)
    mu = (meridian(LAT0, a, e2) + y - Y0) / (a * (1 - e2 / 4 - 3 * e2**2 / 64 - 5 * e2**3 / 256))
    e1 = (1 - math.sqrt(1 - e2)) / (1 + math.sqrt(1 - e2))
    foot = (mu + (3 * e1 / 2 - 27 * e1**3 / 32) * math.sin(2 * mu)
            + (21 * e1**2 / 16 - 55 * e1**4 / 32) * math.sin(4 * mu)
            + (151 * e1**3 / 96) * math.sin(6 * mu) + (1097 * e1**4 / 512) * math.sin(8 * mu))
    c, t = ep2 * math.cos(foot)**2, math.tan(foot)**2
    root = 1 - e2 * math.sin(foot)**2
    n, r = a / math.sqrt(root), a * (1 - e2) / root**1.5
    d = (x - X0) / n
    lat = foot - (n * math.tan(foot) / r) * (
        d**2 / 2 - (5 + 3 * t + 10 * c - 4 * c**2 - 9 * ep2) * d**4 / 24
        + (61 + 90 * t + 298 * c + 45 * t**2 - 252 * ep2 - 3 * c**2) * d**6 / 720)
    lon = LON0 + (d - (1 + 2 * t + c) * d**3 / 6
                  + (5 - 2 * c + 28 * t - 3 * c**2 + 8 * ep2 + 24 * t**2) * d**5 / 120) / math.cos(foot)
    return lat, lon


def to_wgs84(x, y):
    """(위도, 경도), 도 단위."""
    lat, lon = tm_to_bessel(x, y)
    a, f = BESSEL
    e2 = f * (2 - f)
    n = a / math.sqrt(1 - e2 * math.sin(lat)**2)
    p = n * math.cos(lat) * math.cos(lon), n * math.cos(lat) * math.sin(lon), n * (1 - e2) * math.sin(lat)
    rx, ry, rz = ROTATION
    u = SHIFT[0] + SCALE * (p[0] - rz * p[1] + ry * p[2])
    v = SHIFT[1] + SCALE * (rz * p[0] + p[1] - rx * p[2])
    w = SHIFT[2] + SCALE * (-ry * p[0] + rx * p[1] + p[2])
    a, f = WGS84
    e2 = f * (2 - f)
    flat = math.hypot(u, v)
    lat = math.atan2(w, flat * (1 - e2))
    for _ in range(6):
        n = a / math.sqrt(1 - e2 * math.sin(lat)**2)
        lat = math.atan2(w + e2 * n * math.sin(lat), flat)
    return math.degrees(lat), math.degrees(math.atan2(v, u))


def point(row):
    """행의 TM 좌표 (x, y). 비었거나 숫자가 아니면 None."""
    try:
        x, y = float(row["좌표정보(X)"]), float(row["좌표정보(Y)"])
    except (KeyError, ValueError):
        return None
    return (x, y) if x and y else None


def nearest(origin, points):
    """points: [(식별 값, (x, y))]. (식별 값, 거리 m) 또는 None. 거리는 TM 평면 직선거리다."""
    best = min(((math.dist(origin, p), i) for i, (_, p) in enumerate(points)), default=None)
    return (points[best[1]][0], best[0]) if best else None


def haversine(a, b):
    """WGS84 위경도 두 점의 거리(m). 검산용."""
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    h = math.sin((lat2 - lat1) / 2)**2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2)**2
    return 2 * 6371008.8 * math.asin(math.sqrt(h))
