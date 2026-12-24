# Measuring oil storage from satellite images

I tried to work out how much oil is sitting in the tanks at Cushing, Oklahoma, by measuring the shadows inside them in free satellite images. Cushing is where US WTI crude futures are delivered, so a lot of people watch how full it is.

**Did it work?** Sort of. It can tell when stocks are high or low, but I was out by 2.9 million barrels on average, on stocks of 21 to 61 million. That's nowhere near good enough to follow weekly changes.

![Satellite readings against official stocks for three winters](charts/three_winters.png)

## Why I built it

Most of my projects have been in sports prediction markets, looking for small quantitative edges. I wanted to know if I could do the same in financial markets, and oil seemed like a fun place to start.

## How it works

A lot of oil tanks have a roof that floats on the oil. When the tank empties, the roof drops and the wall casts a bigger shadow inside. Measure the shadow and you can work out how full the tank is.

1. Download winter images of Cushing, when the sun is low and the shadows are long.
2. Find the big storage tanks. I ended up using 158.
3. Line every image up using roads and fields.
4. Work out how far down each roof is, and turn that into barrels.
5. Add it all up and check it against the official weekly figures from the US Energy Information Administration (EIA).

## Results

| Test | Average miss (million barrels) |
|---|---|
| Winter 2019-20, predicted from the other two winters | **2.3** |
| Same winter, just guessing the average of the other two | 3.6 |
| All 24 images, each predicted from the rest | 2.9 |

The 2.3 comes with a catch. My first go at that winter missed by 5.0, and I then fixed how the images were lined up, so it isn't a completely blind test. The [full story, including what went wrong, is here](docs/validation.md).

## Why you couldn't trade it

- **The error is bigger than the thing you'd be trading on.** I miss by 2.9 million barrels. Stocks usually move about 1.1 million in a week.
- **A basic forecast does better.** Using only past EIA figures, you can get the weekly change to within 0.9 million on average.
- **It's incredibly sensitive.** Shift an image north or south by one metre and the answer moves by about 5 million barrels. Each pixel covers 10 metres.
- **There are big gaps.** It only works in low winter sun, and cloud ruins some of those days too.

I never tested it against prices. It wasn't accurate enough to be worth it.

## Try it

```
pip install -r requirements.txt
python src/compare.py
```

That redraws the chart from my saved readings. If you want to run the whole thing from the raw images, [here's how](docs/reproduce.md).

## What's in here

```
src/      the Python scripts
data/     EIA figures, the tank list and my readings
charts/   the results chart and tank map
docs/     what went wrong, and how to run it yourself
```

## Credits

Contains modified Copernicus Sentinel data 2019-2026, downloaded through Earth Search by Element 84. Stock figures are from the EIA. I built this with AI help (Claude) on the code and analysis. It's a learning project, not financial advice.
