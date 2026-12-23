# FINDINGS: the event-study design and its gates (decision audit)

Run 2026-12-23 (S22, Opus 5.6) on `896348f`. Target: `docs/SPEC_event_study.md`, `docs/SPEC_gates.md`, `src/gates.py`. First audit of this target.

**Blinding kept.** The run read counts, before-year values (2012–2016) and untreated accounts only. No treated after-year value was read. No G1, G2 or G4 figure was computed or printed: placebo spreads are given as ratios only.

Nothing is published yet, so no published number is wrong. Two gates cannot do the job they were written for. Both can be fixed before T-17 runs them.

## Verdicts, top down

| Level | Verdict | One line |
|---|---|---|
| L0 Publish an assessed-value effect at all | SOUND | "In assessed value" is the honest label, and a failed gate is itself published. |
| L1 What the number means | CONDITIONAL | The headline rests on the five-year sales window, which was not read for the 2012–2022 rolls. It had no assumptions row (now A-6). |
| L2 Metro Line identification (G4) | **UNSOUND** | G4 looks for the airport's effect in the two rolls that can barely show it. |
| L3 Valley Line SE before-years (G2) | **UNSOUND** | The reference roll is after funding, so the 2012–2014 test fails on the anticipation it was meant to tolerate. |
| L4 Placebo band (G1, G2, G4, and the headline's uncertainty) | CONDITIONAL | Scattered pretend stations give too narrow a band for a real line, whose stations sit together. |
| L5 Granularity (G3) | CONDITIONAL | The share is high, but it does not show that distance is what varies. |
| L6 Composition (G5), sample, weights | SOUND | Two items on the T-18 list are smaller than they looked. |
| L7 Code | SOUND for what it was told to do | `betas`, `blind`, `g2` and `g4` read as the spec describes. The faults above are in the spec. |

## F1 (L2). G4 cannot see the confound it guards against

G4 passes when accounts near the former airport show no shift at the 2015 or 2016 roll. By the spec's own ramp (`docs/SPEC_event_study.md` §3A), the share of each roll's sales window after the 2013-11-30 closure is:

| Roll | 2015 | 2016 | 2017 | 2018 | 2019 | 2020–2023 |
|---|---|---|---|---|---|---|
| Share after closure | 12% | 32% | 52% | 72% | 92% | 100% |

The headline is the 2022–2023 average, at 100%. An airport effect of 5% would show as about 0.6% and 1.6% in G4, inside any plausible band, then reach the headline in full. The change from 2016 to 2022 alone carries 68% of it.

The exposure is close to total: 699 of the 700 house-like and all 659 condo accounts in the Metro Line's 0–800 m ring are within 1,600 m of the airport. So are 6,555 of its 16,366 house-like comparison accounts (40%) and 1,113 of 3,054 condos (36%), which mixes the airport into the comparison side too.

- **Sharpest counter-argument:** the closure was expected for years, so its effect may already be in by 2015. Then G4 has nothing to find, and a pass still says nothing about 2022–2023.
- **Would change the verdict:** evidence that the assessment model reacts to an event within one or two rolls.
- **Proposed fix:** read G4 at the headline rolls too (2022 and 2023, against 2014 and against 2016). Its accounts are not in a treated ring, so spec §2's blinding allows this. Then choose, before seeing any result, whether the Metro Line's comparison group is the airport-side accounts only (6,555 and 1,113), which share the closure, or excludes them.

## F2 (L3). Valley Line SE's G2 fails on anticipation, by construction

The 2026-11-16 decision judges G2 on 2012–2014 so that "a real anticipation effect" would not block publication, and reports 2015 as possible anticipation. But every β is measured against 2016, which is after funding. An effect of funding sits in the reference, so it appears in 2012–2014 with the sign reversed.

Synthetic check through `gates.betas`: no difference before 2015, then a +5% shift from the 2015 roll.

| Reference | 2012 | 2013 | 2014 | 2015 | 2016 |
|---|---|---|---|---|---|
| 2016 (as built) | −5% | −5% | −5% | 0% | – |
| 2014 | 0% | 0% | – | +5% | +5% |

As built, the judged years carry the shift and the year meant to reveal it reads zero. A gradual effect does the same in part: by the ramp, 26% of a funding effect is in the 2016 roll and 6% in 2015.

- **Sharpest counter-argument:** if funding had no effect, the reference roll does not matter.
- **Would change the verdict:** nothing found; this is arithmetic.
- **Proposed fix:** for Valley Line SE's G2 only, use 2014 as the reference, judge 2012 and 2013, and report 2015 and 2016 as "after funding". The headline keeps 2016. The cost is two judged years instead of three.

## F3 (L4). The placebo band is too narrow for a real line

Pretend stations are drawn independently across the city. Real ones are neighbours: Kingsway and NAIT are 977 m apart, so their rings overlap, and the nine Valley Line SE stations lie in one 9.2 km corridor. In the first 300 module draws the median span between stations was 7.1 km and 20.5 km. Independent places average out local shocks; one corridor does not.

House-like accounts, log change 2012 to 2016, untreated accounts only, 400 sets each, grouped sets against scattered ones:

| Line | Width of the middle 95%, grouped ÷ scattered (bootstrap 95%) | SD ratio |
|---|---|---|
| Metro (2 stations within 1.3 km) | 1.26 (1.12–1.38) | 1.31 |
| Valley Line SE (9 stations within 4.6 km of the first) | 2.22 (1.73–2.79) | 1.84 |

G1 would therefore pass too easily, and an estimate could be called "outside the band" when it is not. For G2 and G4 the narrow band errs the other way, towards failing. For condos an earlier 300-draw run showed little difference (width ratios 1.10 and 1.01).

A second gap: a typical pretend Metro ring holds about 2,500 house-like accounts and the real one 700, partly because the real ring loses its MacEwan side.

- **Limits:** no market-area rule (T-1 is missing). Applying it should shrink the gap, because shared market-area movements cancel. A disc is also not a corridor. The direction is solid; the size is not.
- **Proposed fix:** draw each set with the real line's spacing: the first station at random, the others within the real line's span of it. The 2026-12-08 row turned down a rigid copy because it probably does not fit. A loose cluster does fit: all 300 Valley Line SE sets were found in 300 tries, though that check ignored neighbourhood kind.

## F4 (L5). G3's pass does not support a distance gradient

G3 found 50–79% of the variation within neighbourhoods, against the 20% rule and the spec's expectation of a low share. But the share counts any account-level movement, including renovations and corrections, as within-neighbourhood variation. No-flag accounts:

| Line, group | Share | After clipping the 1% tails | Share of squared deviation from the top 1% of rows | Similarity of accounts in the same 200 m block (0 to 1) |
|---|---|---|---|---|
| Metro, house-like | 0.51 | 0.42 | 40% | 0.08 |
| Metro, condo | 0.69 | 0.61 | 45% | 0.30 |
| Valley Line SE, house-like | 0.52 | 0.37 | 57% | 0.08 |
| Valley Line SE, condo | 0.79 | 0.72 | 44% | 0.38 |

**Corrected 2026-12-23:** the last column paired condo units in the same building. Measured on yearly changes and only between different points, no-flag similarity is 0.09 and −0.06 for the Metro Line (house-like, condo) and 0.12 and 0.07 for Valley Line SE.

Near neighbours share very little of the within-neighbourhood movement, for houses and condos alike, so most of it is not about location. The gate still passes after clipping.

- **Proposed fix:** keep the 20% rule but do not read it as support for a gradient. Report the block similarity beside it, and let the ring placebo bands decide whether the two rings differ.

## F5 (L3). A G2 pass is weak evidence

G2 passes when the before-year gap is inside the placebo band, so a noisier design passes more easily. A drift too small to fail G2 can keep growing for six more rolls. G1's ±3 points caps the noise but not the drift. **Proposed fix:** with the headline, publish how large a continued before-year drift would have to be to explain it away (T-7).

## For T-18

- **Item 1, `1991+` band: approve.** Houses built in 2012 rose 8.2% (log) from 2012 to 2016, against 8.5% for 2011 builds and 8.7% for 1991–2010. No partial-assessment jump. Two are in the Metro Line's 0–800 m ring and 13 in Valley Line SE's.
- **Item 2, downtown-edge rule: approve.** It is what the 2026-11-16 row says, and 114,811 overstates the loss: most of those accounts are out of range or near another station anyway. It removes 4,802 otherwise eligible Metro house-like accounts (23%) and 1,766 condos (37%); for Valley Line SE, 5,053 (14%) and 953 (11%).
- **Items 5 and 9 (placebo draws):** settle with F3.
- **Item 7:** correct for the 0–800 m pretend ring. The 0–1,600 m pretend ring used by G4 can reach treated accounts, but only at 2014–2016, which are not blanked. It would matter if F1's fix reads 2022–2023: that ring must then drop accounts near real stations.
- Items 3, 4, 6 and 8: no objection found.

## Not checked

The linker's output, the events table's dates against their sources, the weights once market areas exist, and G1, G2 and G4 on real data. The full PR #38 test-breaking run was not repeated.

## What this run got wrong

- **F4's condo similarity (0.30 and 0.38) was wrong as evidence of location.** It mostly measured units in one building being reassessed together. The code review of the fix found it; the corrected figures are in F4.
- **F3's first version was not like for like.** Valley Line SE's scattered sets followed neighbourhood kind and the grouped sets did not. It gave a width ratio of 1.23; the repeat, with both kind-free, gave 2.22. A figure that moves that much with the setup should be read for direction only.
- **Two suspicions were wrong.** I expected 2012 builds to jump in 2013–2016 as partly built houses, and the downtown-edge rule to gut the comparison group. Neither held.
- **F4 mixes periods.** The share uses yearly changes; the block similarity uses the 2012–2016 change, clipped. Do not multiply them.
- **F1 leans on the ramp, which is itself unverified (A-6).** If the City weights recent sales heavily, G4 sees more than 12% and 32%.
