# Addendum 11 (2026-12-18 ~12:25 Bogota) - PP Under assists structures with DISTINCT TEAMS enforced + structure placebo x20 (run 50346000401, commits 38e530ac/c18312c9/1d85dfc1; STP lines).

Rule: Power/Flex weighted ROI > 0 AND positive in BOTH last and older blocks.
Result: NO stack qualifies (160 stack-structures). The addendum 10 watch items fail once same-team legs are removed:
| Stack | Power2 | Note |
|---|---|---|
| sg_b2b top10 M2 | +2.8% w; cur_post -3.2, cur_pre +23.5, last +8.6, older -5.7 | older negative; placebo mean -23.5% sd 6.6 (max -11.5) |
| sg_b2b top10 M3 | +8.0% w; -3.2/+76.5/+15.5/-7.7 | older negative |
| sg_b2b top10 M4 Flex4 | -8.0% | negative |
| sg_mintr_lo top20 M3 Power3 (best weighted) | +15.0% w; +35.5/+111.8/+0.0/-14.9 | older -14.9, last 0.0; placebo mean -24.6% sd 12.9 max +4.4 |
| sg_rest_lo top20 M3 | +9.0% w; +16.1/+41.2/+11.1/-19.2 | older -19.2 |
Reading: structures built from the real distinct-team legs beat the matched random placebo (placebo is -23% to -40%, as random Under assists legs are -10% each) and are positive in the three newest blocks (cur_post, cur_pre, last for rest/b2b), but NOT in the oldest season (24-25) and the n of all-hit days is tiny (13-36% of 160 days). So: a current-season/last-season structure edge exists for Power3 on Under assists with the rest/minutes/b2b signals, but fails multi-season certification. Status: WATCH (not certified). Season weights give it +9..+15% only because cur_post/cur_pre weights dominate (31+17 days).
Note: 160 ST lines are 80 stacks printed twice (SIG=1 loads each set twice) - no effect.

# UD Under points sweep (run 50336014449 re-pull)
55 rows n>=150, weighted>0, positive in >=3 blocks. Best tr10 top10->hre top1: +10.2% w n263 (cur_post +27.6/28d, cur_pre +5.0/17d, last +1.6/211d, older +2.0/7d). Older has only 7 days; last ~0%. Status: WATCH (current-season only).
