# Running it yourself

You don't need an account or a key. Run these from the main project folder:

```
pip install -r requirements.txt
python src/download_sentinel2.py --start 2019-11-15 --end 2020-02-04
python src/download_sentinel2.py --start 2020-11-15 --end 2021-02-04
python src/download_sentinel2.py --start 2025-11-15 --end 2026-02-04
python src/measure_tanks.py
python src/compare.py
```

You might end up with a few images I didn't use. I threw out three dates because of cloud or snow, and they're listed in `measure_tanks.py`. For anything else, have a look in `cushing_s2/previews` and delete the matching image if it's cloudy.

| Script | What it does |
|---|---|
| `download_sentinel2.py` | Gets the images of Cushing |
| `find_tanks.py` | Finds the big tanks and draws the map |
| `measure_tanks.py` | Works out how full each tank is from its shadow |
| `compare.py` | Checks my readings against the EIA figures and draws the chart |
| `baseline.py` | The basic forecasts I was trying to beat |
