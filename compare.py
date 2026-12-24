"""Compare the satellite readings with official EIA stocks, and draw the chart.

Run:  python compare.py          (works without downloading any images)

The line turning readings into barrels is fitted on two winters only, then
used to predict the third, 2019-20.
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from baseline import load

TEST = "2019-20"
STYLE = {"2020-21": ("#f47230", "s"), "2019-20": ("#191919", "D"), "2025-26": ("#257de0", "o")}


def main():
    eia = load("data/eia_weekly_cushing.xls")
    t = pd.read_csv("data/satellite_readings.csv", parse_dates=["date"])
    dates = pd.DatetimeIndex(t["date"])
    t["eia"] = eia.reindex(eia.index.union(dates)).interpolate("time").reindex(dates).to_numpy()

    train, test = t[t.winter != TEST], t[t.winter == TEST]
    line = np.polyfit(train.reading, train.eia, 1)
    miss = (np.polyval(line, test.reading) - test.eia).abs().mean()
    guess = (train.eia.mean() - test.eia).abs().mean()
    print(f"{TEST}, predicted from the other winters ({len(test)} images)")
    print(f"  average miss {miss:.1f} million barrels, against {guess:.1f} for guessing the average")

    x, y = t.reading.to_numpy(), t.eia.to_numpy()
    left_out = [np.polyval(np.polyfit(np.delete(x, i), np.delete(y, i), 1), x[i])
                for i in range(len(x))]
    print(f"All {len(t)} images, each predicted from the rest")
    print(f"  average miss {np.abs(left_out - y).mean():.1f} million barrels, "
          f"correlation {np.corrcoef(x, y)[0, 1]:.2f}")
    print("Correlation within each winter")
    for w, part in t.groupby("winter"):
        print(f"  {w}: {part.reading.corr(part.eia):.2f} ({len(part)} images)")

    ink, muted = "#191919", "#666666"
    fig, ax = plt.subplots(figsize=(10, 6.4), dpi=160)
    ends = np.array([14.5, 33])
    ax.plot(ends, np.polyval(line, ends), color="#9c9c9c", lw=1.5, zorder=1)
    ax.text(23.1, 43.8, "Line set from the two\nother winters only", color=muted,
            fontsize=9.5, ha="right", va="bottom")
    for w, (colour, marker) in STYLE.items():
        part = t[t.winter == w]
        ax.scatter(part.reading, part.eia, s=80, color=colour, marker=marker, edgecolor="white",
                   lw=1.3, zorder=3, label=f"Winter {w}" + (" (test winter)" if w == TEST else ""))
    ax.set_xlabel("Satellite reading, before scaling (million barrels)", color=muted)
    ax.set_ylabel("Official EIA stocks (million barrels)", color=muted)
    ax.set_ylim(15, 66)
    ax.grid(color="#e7e7e7", lw=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(colors=muted, length=0)
    for side in ax.spines.values():
        side.set_visible(False)
    ax.legend(frameon=False, loc="upper left", labelcolor=ink)
    fig.suptitle("Free satellite images show how full Cushing is, but not week to week",
                 x=0.075, ha="left", fontsize=14.5, weight="bold", color=ink)
    fig.text(0.075, 0.015,
             f"{len(t)} low-sun images, 158 tanks at Cushing, Oklahoma. Image alignment was improved "
             "after a first attempt at the test winter failed.\nContains modified Copernicus Sentinel "
             "data 2019-2026. Official figures: US Energy Information Administration.",
             fontsize=8.5, color=muted)
    fig.subplots_adjust(left=0.075, right=0.97, top=0.91, bottom=0.18)
    fig.savefig("charts/three_winters.png")
    print("Saved charts/three_winters.png")


if __name__ == "__main__":
    main()
