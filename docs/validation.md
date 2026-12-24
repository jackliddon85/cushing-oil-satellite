# What went wrong, and how far to trust it

## The 0.98 that fooled me

My first result, on winter 2025-26, had a 0.98 correlation with the official figures. I thought I'd cracked it.

I hadn't. The sun was climbing over the same weeks that stocks were rising. Higher sun means shorter shadows, and shorter shadows make tanks look fuller. Part of what I was measuring was the time of year.

## What happened when I tested it properly

**Winter 2020-21.** Stocks fell while the sun climbed, so this was a good way to catch the problem. My estimates came out about 17 million barrels too low, and in February and March they crept up while real stocks went down. After that I only used images with the sun below about 34 degrees, and set the scaling using two winters instead of one.

**Winter 2019-20.** This failed too, with an average miss of 5.0 million barrels. One of the images turned out to be about 13 metres out of place. I'd been lining images up using the tanks themselves, so I switched to roads and fields, and the miss dropped to 2.3.

I made that last fix after seeing the bad result, so 2.3 isn't a completely fair score. It also made winter 2025-26 worse. The proper next step would be to test it once on a winter I haven't looked at.

## How good is it really?

Across all 24 images the correlation is still 0.98, but don't read much into that. It's mostly because some winters had far more oil than others. Within a single winter it's a lot less impressive:

| Winter | Images | Correlation |
|---|---|---|
| 2020-21 | 10 | 0.82 |
| 2019-20 | 5 | 0.57 |
| 2025-26 | 9 | 0.03 |

## Other things to know

- It only works from about mid-November to early February.
- The shadows are two or three pixels long at best, so being a metre or two out makes a big difference.
- I assumed every tank wall is 14.6 metres high. They won't all be.
- The 158 tanks are the ones whose roofs clearly moved in winter 2025-26. I left out the smaller ones.
- The tank finder isn't perfect. A few of the circles below are on things that aren't tanks.

![Map of the 199 detected tanks](../charts/tank_map.png)
