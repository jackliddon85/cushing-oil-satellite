"""Download cloud-screened Sentinel-2 crops of the Cushing, Oklahoma oil tank farms.

Setup:   pip install rasterio requests numpy pillow
Try it:  python download_sentinel2.py --start 2025-06-01 --end 2025-07-31
Full:    python download_sentinel2.py --start 2020-01-01 --end 2025-12-31

No account or key needed. Only the small area of interest is read from each
scene, not the full image. Safe to stop and re-run: finished dates are skipped.

Output (in ./cushing_s2):
  images/YYYY-MM-DD.tif   blue, green, red, near-infrared, 10 m pixels
  previews/YYYY-MM-DD.png quick-look picture, for checking by eye
  scenes.csv              date, sun angles, cloud share, for every date checked
"""
import argparse
import csv
from collections import defaultdict
from pathlib import Path

import numpy as np
import rasterio
import requests
from PIL import Image
from rasterio.enums import Resampling
from rasterio.transform import from_origin
from rasterio.vrt import WarpedVRT
from rasterio.warp import transform_bounds

STAC_URL = "https://earth-search.aws.element84.com/v1/search"
COLLECTION = "sentinel-2-l2a"
BANDS = ["blue", "green", "red", "nir"]
# West, south, east, north. Check the first preview and adjust if tanks are cut off.
CUSHING = (-96.80, 35.89, -96.71, 35.98)
CRS = "EPSG:32614"  # UTM zone 14N, in metres
PIXEL = 10
# Scene classes: 3 cloud shadow, 8 and 9 cloud, 10 thin cirrus. 0 is no data.
CLOUD_CLASSES = [3, 8, 9, 10]
FIELDS = ["date", "status", "scene_id", "cloud_share", "missing_share",
          "sun_azimuth", "sun_elevation", "boa_offset_applied"]


def make_grid(bbox):
    """One fixed pixel grid, so every date lines up exactly."""
    w, s, e, n = transform_bounds("EPSG:4326", CRS, *bbox)
    w, s = np.floor(w / PIXEL) * PIXEL, np.floor(s / PIXEL) * PIXEL
    e, n = np.ceil(e / PIXEL) * PIXEL, np.ceil(n / PIXEL) * PIXEL
    return {"crs": CRS, "transform": from_origin(w, n, PIXEL, PIXEL),
            "width": int((e - w) / PIXEL), "height": int((n - s) / PIXEL)}


def search(bbox, start, end):
    """Return every matching scene, following result pages."""
    body = {"collections": [COLLECTION], "bbox": list(bbox), "limit": 100,
            "datetime": f"{start}T00:00:00Z/{end}T23:59:59Z"}
    url, items = STAC_URL, []
    while url:
        reply = requests.post(url, json=body, timeout=60)
        reply.raise_for_status()
        page = reply.json()
        items += page["features"]
        nxt = next((l for l in page.get("links", []) if l["rel"] == "next"), None)
        url = nxt["href"] if nxt else None
        if nxt:
            body = nxt.get("body", body)
    return items


def read(url, grid, resampling):
    with rasterio.open(url) as src:
        with WarpedVRT(src, resampling=resampling, src_nodata=0, nodata=0, **grid) as vrt:
            return vrt.read(1)


def process_date(date, items, grid, out, max_cloud):
    # Neighbouring tiles overlap: keep the one covering most of our area.
    best = None
    for item in items:
        scl = read(item["assets"]["scl"]["href"], grid, Resampling.nearest)
        missing = float((scl == 0).mean())
        if best is None or missing < best[0]:
            best = (missing, item, scl)
    missing, item, scl = best
    valid = scl != 0
    cloud = float(np.isin(scl[valid], CLOUD_CLASSES).mean()) if valid.any() else 1.0
    prop = item["properties"]
    row = {"date": date, "scene_id": item["id"], "cloud_share": round(cloud, 3),
           "missing_share": round(missing, 3),
           "sun_azimuth": prop.get("view:sun_azimuth"),
           "sun_elevation": prop.get("view:sun_elevation"),
           "boa_offset_applied": prop.get("earthsearch:boa_offset_applied")}
    if missing > 0.05:
        return {**row, "status": "incomplete"}
    if cloud > max_cloud:
        return {**row, "status": "cloudy"}

    data = np.stack([read(item["assets"][b]["href"], grid, Resampling.nearest)
                     for b in BANDS])
    target = out / "images" / f"{date}.tif"
    partial = target.with_suffix(".part")
    with rasterio.open(partial, "w", driver="GTiff", count=len(BANDS),
                       dtype=data.dtype, nodata=0, compress="deflate",
                       predictor=2, **grid) as dst:
        dst.write(data)
        dst.descriptions = tuple(BANDS)
    partial.replace(target)

    rgb = data[[2, 1, 0]].astype("float32")
    lo, hi = np.percentile(rgb, [2, 99])
    rgb = (np.clip((rgb - lo) / max(hi - lo, 1), 0, 1) * 255).astype("uint8")
    Image.fromarray(rgb.transpose(1, 2, 0)).save(out / "previews" / f"{date}.png")
    return {**row, "status": "saved"}


def main():
    p = argparse.ArgumentParser(description="Download Sentinel-2 crops of Cushing")
    p.add_argument("--start", required=True, help="YYYY-MM-DD")
    p.add_argument("--end", required=True, help="YYYY-MM-DD")
    p.add_argument("--max-cloud", type=float, default=0.3,
                   help="skip dates with more cloud than this over the area (0 to 1). "
                        "Not stricter by default: white tank roofs can be mistaken for cloud")
    p.add_argument("--out", type=Path, default=Path("cushing_s2"))
    a = p.parse_args()
    for sub in ("images", "previews"):
        (a.out / sub).mkdir(parents=True, exist_ok=True)

    log = a.out / "scenes.csv"
    rows = {}
    if log.exists():
        with log.open(newline="") as f:
            rows = {r["date"]: r for r in csv.DictReader(f)}

    by_date = defaultdict(list)
    for item in search(CUSHING, a.start, a.end):
        by_date[item["properties"]["datetime"][:10]].append(item)
    print(f"Found {len(by_date)} dates")

    grid = make_grid(CUSHING)
    # These settings stop the reader listing whole folders, and retry dropped connections.
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",
                      GDAL_HTTP_MAX_RETRY=4, GDAL_HTTP_RETRY_DELAY=2):
        for n, date in enumerate(sorted(by_date), 1):
            old = rows.get(date)
            if old and (old["status"] == "saved" or old["status"] == "incomplete"
                        or float(old["cloud_share"]) > a.max_cloud):
                continue
            try:
                row = process_date(date, by_date[date], grid, a.out, a.max_cloud)
            except (rasterio.errors.RasterioError, KeyError) as err:
                print(f"[{n}/{len(by_date)}] {date} failed, re-run to retry: {err}")
                continue
            rows[date] = row
            with log.open("w", newline="") as f:
                w = csv.DictWriter(f, FIELDS)
                w.writeheader()
                w.writerows(rows[d] for d in sorted(rows))
            print(f"[{n}/{len(by_date)}] {date} {row['status']} "
                  f"(cloud {row['cloud_share']:.0%})")
    saved = sum(r["status"] == "saved" for r in rows.values())
    print(f"Done: {saved} usable images in {a.out / 'images'}")


if __name__ == "__main__":
    main()
