# Measuring oil storage from space

Can free satellite images show how much oil is in storage? **Roughly, yes. Week to week, no.**

This project estimates how full the tanks at Cushing, Oklahoma are from the shadows inside them, then checks the estimates against official US figures. Cushing is the delivery point for US WTI crude oil futures, so its stock level is closely watched.

![Satellite readings against official stocks for three winters](charts/three_winters.png)

## How it works

Many oil tanks have a roof that floats on the oil. When the tank empties, the roof sinks and the tank wall casts a longer shadow on it.

1. **Download** Sentinel-2 images of Cushing (free, 10 m pixels).
2. **Find** the large tanks automatically: 199 detected, 158 used.
3. **Align** each image to a reference using roads and fields.
4. **Measure** each roof's depth by drawing the tank at many depths and keeping the best match.
5. **Add up** the tanks and compare with weekly figures from the US Energy Information Administration (EIA).

![Map of detected tanks](charts/tank_map.png)

## Results

| Test | Average miss (million barrels) |
|---|---|
| Winter 2019-20, predicted using only the other two winters (5 images) | 2.3 |
| Same winter, guessing the average of the other two | 3.6 |
| All 24 images, each predicted from the other 23 | 2.9 |

Official stocks ranged from 21 to 61 million barrels on these dates.

The overall correlation is 0.98, but that mostly reflects big differences *between* winters. Within a winter it is 0.82 (2020-21), 0.57 (2019-20) and 0.03 (2025-26).

For comparison, `baseline.py` forecasts the next weekly change from past EIA figures alone and misses by 0.9 million barrels on average. **The satellite method does not beat that, so it is not a trading signal.**

## What went wrong along the way

- **The first result was too good.** On winter 2025-26 alone, the correlation was 0.98. The sun was climbing over the same weeks that stocks rose, and higher sun shortens shadows, which makes tanks look fuller.
- **It then failed on winter 2020-21**, when stocks fell while the sun climbed. After that I used only images with the sun below about 34 degrees.
- **It failed again on winter 2019-20**, with an average miss of 5.0. One image was about 13 m out of place. I switched to aligning images on roads and fields instead of tanks.

The alignment fix came after seeing the 2019-20 failure, so 2.3 is not a fully blind result. The fix also made winter 2025-26 worse. A new, untouched winter would be a fairer test.

## Limitations

- It only works from about mid-November to early February, when the sun is low enough.
- A shadow is only two or three pixels long, so being a metre or two out changes the answer.
- All tank walls are assumed to be 14.6 m high.
- The 158 tanks were chosen as those whose roofs visibly moved in winter 2025-26. Smaller tanks are left out.
- Some tank detections are wrong (see the map).

## Run it

To redraw the chart without downloading any images:

```
pip install -r requirements.txt
python compare.py
```

To run everything:

```
python download_sentinel2.py --start 2019-11-15 --end 2020-02-04
python download_sentinel2.py --start 2020-11-15 --end 2021-02-04
python download_sentinel2.py --start 2025-11-15 --end 2026-02-04
python measure_tanks.py
python compare.py
```

The downloader may save some images I did not use. Three are rejected by date in `measure_tanks.py` for cloud or snow. Check any others by eye in `cushing_s2/previews`.

| File | What it does |
|---|---|
| `download_sentinel2.py` | Downloads the Cushing area from each satellite pass |
| `find_tanks.py` | Finds the large tanks and draws the map |
| `measure_tanks.py` | Estimates the oil in each tank from its shadow |
| `compare.py` | Compares the readings with EIA figures and draws the chart |
| `baseline.py` | The simple forecasts to beat |

## Credits

Contains modified Copernicus Sentinel data 2019-2026, accessed through Earth Search by Element 84. Stock figures are from the US Energy Information Administration.

Built with AI help (Claude) on the code and analysis. This is a learning project, not financial advice.
