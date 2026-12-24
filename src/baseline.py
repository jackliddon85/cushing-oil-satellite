"""How well can you forecast Cushing stocks without any satellite images?

Setup:  pip install pandas numpy xlrd
Run:    python src/baseline.py

Predicts each week's change using only the weeks before it, then checks how
far out it was. If the satellite can't beat this, it isn't adding anything.
"""
import sys

import numpy as np
import pandas as pd

FILE = sys.argv[1] if len(sys.argv) > 1 else "data/eia_weekly_cushing.xls"
TEST_START = "2015-01-01"


def load(path):
    df = pd.read_excel(path, sheet_name="Data 1", skiprows=2)
    df.columns = ["date", "stocks"]
    df = df.dropna().set_index("date")["stocks"].astype(float)
    return df / 1000  # million barrels


def build_forecasts(stocks):
    change = stocks.diff()
    out = pd.DataFrame({"actual": change})
    out["no_change"] = 0.0
    out["last_change"] = change.shift(1)

    # Average change at the same time of year over the previous 5 years.
    seasonal = [np.mean([change.asof(d - pd.Timedelta(weeks=52 * k)) for k in range(1, 6)])
                if d >= change.index[0] + pd.Timedelta(weeks=262) else np.nan
                for d in change.index]
    out["seasonal"] = seasonal

    # Regression on the last 4 changes plus the seasonal average.
    # Refitted every week, so it never sees the future.
    X = pd.concat([change.shift(k) for k in range(1, 5)] + [out["seasonal"]], axis=1)
    X.insert(0, "const", 1.0)
    ok = (X.notna().all(axis=1) & change.notna()).to_numpy()
    Xv, yv = X.to_numpy(float), change.to_numpy(float)
    pred = np.full(len(change), np.nan)
    for i in range(len(change)):
        past = np.flatnonzero(ok[:i])
        if ok[i] and len(past) >= 104:
            beta = np.linalg.lstsq(Xv[past], yv[past], rcond=None)[0]
            pred[i] = Xv[i] @ beta
    out["regression"] = pred
    return out


def score(f):
    y = f["actual"]
    rows = {}
    for name in f.columns.drop("actual"):
        p = f[name]
        moved = (y != 0) & (p != 0)
        rows[name] = {
            "avg_miss": (y - p).abs().mean(),
            "rmse": np.sqrt(((y - p) ** 2).mean()),
            "direction_right": (np.sign(y) == np.sign(p))[moved].mean() if moved.any() else np.nan,
        }
    return pd.DataFrame(rows).T


if __name__ == "__main__":
    stocks = load(FILE)
    gaps = stocks.index.to_series().diff().dt.days.dropna()
    print(f"{len(stocks)} weeks, {stocks.index[0]:%d %b %Y} to {stocks.index[-1]:%d %b %Y}, "
          f"gaps other than 7 days: {(gaps != 7).sum()}")
    print(f"Latest: {stocks.iloc[-1]:.1f} million barrels")
    f = build_forecasts(stocks).loc[TEST_START:].dropna()
    print(f"\nTested on {len(f)} weeks from {f.index[0]:%d %b %Y} (million barrels)")
    print(score(f).round(3).to_string())
    f.to_csv("data/baseline_forecasts.csv")
