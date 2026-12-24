"""Find the big storage tanks at Cushing in a cloud-free image.

Run:  python src/find_tanks.py

Reads  data/reference.tif (median of six clear summer 2025 images)
Writes data/tanks_detected.csv and charts/tank_map.png

From above, a tank is a bright circle on darker ground. This slides circles of
different sizes over the image and keeps the best matches. It isn't perfect:
a few circles land on the wrong thing and some tanks get missed.
"""
import cv2
import numpy as np
import pandas as pd
import rasterio
from skimage.feature import peak_local_max

ROI = slice(180, 640), slice(300, 790)  # rows and columns holding the tank farms


def disc_filter(image):
    """Best match at every pixel, and the size of circle that gave it."""
    best = np.full(image.shape, -1e9)
    radius = np.zeros(image.shape)
    clipped = np.clip(image, 0, 5000)
    for r in np.arange(1.5, 5.6, 0.5):
        n = int(np.ceil(r + 2))
        y, x = np.mgrid[-n:n + 1, -n:n + 1]
        dist = np.hypot(x, y)
        disc = np.clip(r + 0.5 - dist, 0, 1)
        ring = np.clip(r + 2 - dist, 0, 1) - disc
        score = (cv2.filter2D(clipped, -1, (disc / disc.sum()).astype("f4"))
                 - cv2.filter2D(clipped, -1, (ring / ring.sum()).astype("f4"))) * r ** 0.3
        better = score > best
        best[better], radius[better] = score[better], r
    return best, radius


def detect(image):
    best, radius = disc_filter(image)
    masked = np.zeros(image.shape)
    masked[ROI] = best[ROI]
    peaks = peak_local_max(masked, min_distance=3, threshold_abs=900)
    found = []
    for row, col in peaks:
        r = radius[row, col]
        centre = image[row - 1:row + 2, col - 1:col + 2].mean()
        ground = np.percentile(image[row - 9:row + 10, col - 9:col + 10], 25)
        # Keep it if it's big, bright and stands out from the ground around it
        if 3 <= r <= 5 and centre > 2700 and centre > 2 * ground:
            found.append((best[row, col], row, col, r))
    found.sort(reverse=True)
    kept = []
    for _, row, col, r in found:
        if all(np.hypot(row - a, col - b) >= 0.8 * (r + q) for a, b, q in kept):
            kept.append((row, col, r))
    return pd.DataFrame(kept, columns=["row", "col", "detected_radius_px"])


def main():
    with rasterio.open("data/reference.tif") as src:
        bands = src.read().astype("f4")
    tanks = detect(bands.mean(0))
    tanks.to_csv("data/tanks_detected.csv", index=False)

    top, left, scale = 190, 295, 4
    crop = bands[:, top:640, left:790]
    picture = (np.clip(crop / 6500, 0, 1) * 255).astype("uint8").transpose(1, 2, 0)  # BGR
    picture = cv2.resize(picture, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    for t in tanks.itertuples():
        centre = (int((t.col - left + 0.5) * scale), int((t.row - top + 0.5) * scale))
        cv2.circle(picture, centre, int(t.detected_radius_px * scale + 2),
                   (255, 220, 0), 2, cv2.LINE_AA)
    cv2.imwrite("charts/tank_map.png", picture)
    print(f"Found {len(tanks)} large tanks. Map saved to charts/tank_map.png")


if __name__ == "__main__":
    main()
