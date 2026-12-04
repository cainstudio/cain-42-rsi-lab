# Exercises and expected answers

**AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL**

Computed from the files in `data/`. Your numbers should match to rounding; if they do not, say so with the command.

| # | Exercise | Expected |
|---|---|---|
| 1 | RSD-1: contrasts with MDE > 0.05 | **40 of 50 (80%)** |
| 2 | RSD-1: median MDE | **0.1644** |
| 3 | RSD-1: class counts | **13 CONFIRMED, 28 UNDERPOWERED, 4 IDENTICAL, 4 INFORMATIVE_NULL, 1 BELOW_SESOI** |
| 4 | PRS-1 `I1_vs_I0` means | **+0.300** and **+0.3125** on the two salts |
| 5 | PRS-1 `I4_vs_I3` means | **0.000** on both (identical by construction) |
| 6 | KSR-34 mean primary: memory vs no memory | **0.8997 vs 0.0762** |
| 7 | KSR-34 poison: verified vs trust | **0.5290 vs 0.4499** |
| 8 | DG7 sparse-strong-0.20: `decide` vs `halving4800` | **2.862 vs 1.462** true findings |
| 9 | CSP-2: `ctd` vs `split` | **2.167 vs ~1.84** (direction holds on both salts) |
| 10 | SIA-19V original suite | **30/137 killed**, **72 harmful survivors** |
| 11 | SIA-19V repaired suite | **111/137 killed**, **99/99 harmful killed** |
| 12 | XLT-1 held-out: tuned vs fixed | **~2.23 vs ~2.23**; the apparent gain does not survive |
| 13 | E155 confirmation | colony arms do **not** clear the general claim at the published bar |

## Questions with no published answer

These are open. A good answer is a signed note, not a tweet.

1. Which RSD-1 CONFIRMED contrast is most fragile to a 0.02 change in SESOI?
2. Does the KSR-34 memory advantage scale with the number of missions, or saturate?
3. Is there any XLT-1 salt where tuning is significantly positive after a paired test?
4. What mutation class would still defeat the repaired SIA-19V suite?
5. If you reran PRS-1 with twice the units, would the random control become decisive?

**AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL**
