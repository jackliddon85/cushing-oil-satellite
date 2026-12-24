"""Work out how full each tank is from the shadow inside it.

Run:  python src/measure_tanks.py          (after download_sentinel2.py)

Reads  cushing_s2/images/*.tif, data/reference.tif, data/tanks.csv
Writes data/satellite_readings.csv

The roof floats on the oil, so when it's low the wall casts a crescent of
shadow on it. For each tank, this draws what it would look like with the roof
at lots of different depths, then picks the one closest to the real image.
"""
import os
from datetime import datetime
from multiprocessing import Pool
from pathlib import Path

import cv2
import numpy as np
import pandas as pd
import rasterio
from scipy.ndimage import gaussian_filter

WINTERS = {"2019-20": ("2019-11-15", "2020-02-04"),
           "2020-21": ("2020-11-15", "2021-02-04"),
           "2025-26": ("2025-11-15", "2026-02-04")}
MAX_SUN = 34  # degrees. Any higher and the shadows are too short to measure
# Images I threw out by eye, before measuring anything
REJECTED = {"2019-12-06": "thin cloud", "2020-11-20": "cloud", "2026-01-28": "snow"}

WALL = 14.6          # wall height in metres (48 ft). I assumed the same for every tank
PIXEL = 10.0         # metres
HALF = 8             # how far to look around each tank, in pixels
SUB = 4              # split each pixel this many times when drawing
DEPTHS = np.arange(0, WALL + 0.1, 0.75)
BARREL = 0.158987    # cubic metres
# Tank tops sit slightly off from the ground, in metres. Median from winter 2020-21
RIM_OFFSET = np.array([0.90, 1.34])

_fine = ((np.arange((2 * HALF + 1) * SUB) + 0.5) / SUB - HALF - 0.5) * PIXEL
FINE_X, FINE_Y = np.meshgrid(_fine, _fine)
_coarse = np.arange(-HALF, HALF + 1) * PIXEL
X, Y = np.meshgrid(_coarse, _coarse)


def sun_position(date, lat=35.94, lon=-96.755, utc_hour=17.2):
    """Roughly where the sun is when the satellite passes over, in degrees."""
    day = datetime.fromisoformat(date).timetuple().tm_yday
    g = 2 * np.pi / 365 * (day - 1 + (utc_hour - 12) / 24)
    eq_time = 229.18 * (0.000075 + 0.001868 * np.cos(g) - 0.032077 * np.sin(g)
                        - 0.014615 * np.cos(2 * g) - 0.040849 * np.sin(2 * g))
    decl = (0.006918 - 0.399912 * np.cos(g) + 0.070257 * np.sin(g)
            - 0.006758 * np.cos(2 * g) + 0.000907 * np.sin(2 * g)
            - 0.002697 * np.cos(3 * g) + 0.00148 * np.sin(3 * g))
    hour = np.radians((utc_hour * 60 + eq_time + 4 * lon) / 4 - 180)
    phi = np.radians(lat)
    elev = np.arcsin(np.sin(phi) * np.sin(decl) + np.cos(phi) * np.cos(decl) * np.cos(hour))
    azim = np.arctan2(-np.cos(decl) * np.sin(hour),
                      np.sin(decl) * np.cos(phi) - np.cos(decl) * np.sin(phi) * np.cos(hour))
    return np.degrees(azim) % 360, np.degrees(elev)


def disc(cx, cy, radius):
    return np.clip((radius - np.hypot(FINE_X - cx, FINE_Y - cy)) / 2.5 + 0.5, 0, 1)


def to_pixels(fine):
    """Blur it like the real camera does, then shrink to 10 m pixels."""
    n = 2 * HALF + 1
    return gaussian_filter(fine, 0.45 * SUB).reshape(n, SUB, n, SUB).mean((1, 3))


def draw_tank(cx, cy, radius, depth, azimuth, elevation):
    """How much of each pixel is sunny roof, and how much is shadow."""
    a = np.radians(azimuth)
    dx, dy = -np.sin(a), np.cos(a)  # direction shadows fall
    stretch = 1 / np.tan(np.radians(elevation))
    tank = disc(cx, cy, radius)
    lit = tank * disc(cx + dx * depth * stretch, cy + dy * depth * stretch, radius)
    outside = np.zeros_like(tank)
    for s in np.linspace(0, 1, 5):
        length = WALL * stretch * s
        outside = np.maximum(outside, disc(cx + dx * length, cy + dy * length, radius))
    return to_pixels(lit), to_pixels(np.maximum(outside, tank) - lit)


def fit_error(patch, mask, lit, shadow):
    A = np.stack([np.ones(mask.sum()), lit[mask], shadow[mask]], 1)
    b = patch[mask]
    amounts, *_ = np.linalg.lstsq(A, b, rcond=None)
    return np.sqrt(((A @ amounts - b) ** 2).mean())


def ground_shift(image, reference, tanks):
    """How far out of place an image is, going by roads and fields, not tanks."""
    keep = np.ones(reference.shape, "u1")
    for t in tanks.itertuples():
        cv2.circle(keep, (int(t.col), int(t.row)), int(t.detected_radius_px + 5), 0, -1)

    def detail(im):
        return np.clip(im - cv2.GaussianBlur(im, (0, 0), 4), -300, 300) * keep
    window = cv2.createHanningWindow(reference.shape[::-1], cv2.CV_32F)
    (sx, sy), _ = cv2.phaseCorrelate(detail(reference), detail(image), window)
    return np.array([sx, sy]) * PIXEL


def measure_image(job):
    path, date = job
    tanks = pd.read_csv("data/tanks.csv")
    with rasterio.open("data/reference.tif") as src:
        reference = src.read().astype("f4").mean(0)
    with rasterio.open(path) as src:
        image = src.read([1, 2, 3]).astype("f4").mean(0)
    azimuth, elevation = sun_position(date)
    shift = ground_shift(image, reference, tanks)
    sx, sy = shift + RIM_OFFSET

    barrels = 0.0
    for t in tanks[tanks.used].itertuples():
        patch = image[t.row - HALF:t.row + HALF + 1, t.col - HALF:t.col + HALF + 1]
        mask = np.hypot(X - t.x_offset_m, Y - t.y_offset_m) < t.radius_m + 18
        for o in tanks.itertuples():  # skip pixels that belong to the tank next door
            dx, dy = (o.col - t.col) * PIXEL, (o.row - t.row) * PIXEL
            if o.Index != t.Index and np.hypot(dx, dy) < 200:
                mask &= np.hypot(X - dx, Y - dy) > o.detected_radius_px * PIXEL + 6
        errors = np.array([fit_error(patch, mask, *draw_tank(
            t.x_offset_m + sx, t.y_offset_m + sy, t.radius_m, d, azimuth, elevation))
            for d in DEPTHS])
        i = errors.argmin()
        depth = DEPTHS[i]
        if 0 < i < len(DEPTHS) - 1:  # get a finer answer between steps
            curve = errors[i - 1] - 2 * errors[i] + errors[i + 1]
            if curve > 0:
                depth += 0.375 * (errors[i - 1] - errors[i + 1]) / curve
        depth = np.clip(depth, 0, WALL)
        barrels += np.pi * t.radius_m ** 2 * (WALL - depth) / BARREL / 1e6
    return {"date": date, "reading": round(barrels, 3), "sun_elevation": round(elevation, 1),
            "shift_x_m": round(shift[0], 1), "shift_y_m": round(shift[1], 1)}


def main():
    jobs, winter_of = [], {}
    for path in sorted(Path("cushing_s2/images").glob("*.tif")):
        date = path.stem
        winter = next((w for w, (a, b) in WINTERS.items() if a <= date <= b), None)
        if winter and date not in REJECTED and sun_position(date)[1] < MAX_SUN:
            jobs.append((str(path), date))
            winter_of[date] = winter
    if not jobs:
        raise SystemExit("No winter images found. Run download_sentinel2.py first (see README).")
    print(f"Measuring {len(jobs)} images. This can take a few minutes.")
    with Pool(min(4, os.cpu_count() or 1)) as pool:
        rows = []
        for row in pool.imap(measure_image, jobs):
            print(f"  {row['date']}  {row['reading']:.1f}")
            rows.append(row)
    out = pd.DataFrame(rows)
    out.insert(1, "winter", out["date"].map(winter_of))
    out.to_csv("data/satellite_readings.csv", index=False)
    print("Saved data/satellite_readings.csv")


if __name__ == "__main__":
    main()
