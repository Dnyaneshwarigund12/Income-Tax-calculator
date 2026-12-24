from __future__ import annotations

BOROUGHS = {"MANHATTAN", "BRONX", "BROOKLYN", "QUEENS", "STATEN ISLAND"}
SPLIT_ZIPS = {"10463": {"BRONX", "MANHATTAN"}}

# NYC DCP groups these ZIP ranges by borough. ZIP codes are USPS delivery codes, not official polygons.
RANGES = (
    (10001, 10282, "MANHATTAN"),
    (10301, 10314, "STATEN ISLAND"),
    (10451, 10475, "BRONX"),
    (11201, 11256, "BROOKLYN"),
    (11001, 11005, "QUEENS"),
    (11040, 11040, "QUEENS"),
    (11101, 11109, "QUEENS"),
    (11351, 11436, "QUEENS"),
    (11691, 11697, "QUEENS"),
)

OTHER_BOROUGH_ZIP = {
    "MANHATTAN": "11201",
    "BRONX": "10001",
    "BROOKLYN": "10001",
    "QUEENS": "10001",
    "STATEN ISLAND": "10001",
}


def zip5(value: str | None) -> str | None:
    digits = "".join(ch for ch in (value or "") if ch.isdigit())
    if len(digits) < 5:
        return None
    return digits[:5]


def borough_for_zip(value: str | None) -> str | None:
    code = zip5(value)
    if code is None:
        return None
    if code in SPLIT_ZIPS:
        return "SPLIT"
    number = int(code)
    for start, end, borough in RANGES:
        if start <= number <= end:
            return borough
    return "UNKNOWN"


def zip_matches_borough(zip_code: str | None, borough: str | None) -> bool | None:
    borough = (borough or "").strip().upper()
    expected = borough_for_zip(zip_code)
    if expected is None or borough not in BOROUGHS:
        return None
    if expected == "SPLIT":
        return borough in SPLIT_ZIPS[zip5(zip_code)]
    if expected == "UNKNOWN":
        return False
    return expected == borough


def in_nyc(lat: float, lon: float) -> bool:
    return 40.4 <= lat <= 41.0 and -74.3 <= lon <= -73.6


def looks_swapped(lat: float, lon: float) -> bool:
    return in_nyc(lon, lat) and not in_nyc(lat, lon)
