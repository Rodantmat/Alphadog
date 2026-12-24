# X2 Underdog day-level exposure caps (research only; nothing live changed)

Script `nba/research_x2_ud_caps.py` (nba-research-run.yml). All 480 variants x 2 price tables x 5 periods: `nba_research.x2_ud_caps_out`.
It executes the data / band-selection part of `research_x2_ud_shadow.py` unchanged, so pool and ranking are v1's
(history table `nba_research.x2_model_legs`, data through 2026-12-21).

**Reproduction:** no-cap K10 = v1's slips (1653 identical); 2026-27 266 slips +26.5u; 2025-26 815 slips +70.0u.

Notation: K legs a day; P / T / G = max legs per player / team / game per day ("-" = none); chunk = v1 pairing;
spread = greedy pairing that draws from the most loaded games and avoids repeating a game pair. 1u per slip.
26A = opening to Nov 8, 26B = from Nov 9. ROI in % at today's table unless marked era.

| variant | slips/day 26-27 | ROI 24-25 | 25-26 | 26A | 26B | 2026-27 | era 25-26 | max DD u 25-26 / 26-27 | losing days 25-26 ; 26-27 | legs/player/day avg / max 26-27 |
|---|---|---|---|---|---|---|---|---|---|---|
| v1: K10, no caps | 4.5 | +5.9 | +8.6 | +11.8 | +9.1 | +10.0 | +0.1 | 49 / 15.5 | 99/189 ; 31/59 | 1.12 / 3 |
| K10 P1 | 4.6 | +3.7 | +9.0 | +18.4 | +5.2 | +9.4 | +0.2 | 37 / 15 | 98 ; 31 | 1 / 1 |
| K10 P2 | 4.5 | +5.9 | +8.6 | +11.8 | +7.1 | +8.6 | +0.1 | 50 / 15.5 | 99 ; 31 | 1.10 / 2 |
| K10 P1 G3 | 4.6 | +6.0 | +8.0 | +11.6 | +9.5 | +10.2 | -0.8 | 29 / 12 | 100 ; 30 | 1 / 1 |
| K10 P1 T2 G3 | 4.5 | +7.8 | +9.0 | +11.6 | +5.7 | +7.5 | +0.1 | 29 / 12.5 | 97 ; 31 | 1 / 1 |
| K10 P1 T3 G2 | 4.1 | +7.6 | +5.3 | +20.3 | +12.6 | +14.9 | -3.7 | 31.5 / 10 | 96 ; 24 | 1 / 1 |
| K10 T1 (any P) | 4.0 | +2.9 | +1.1 | +6.8 | +4.1 | +4.8 | -7.9 | 31 / 21 | 106 ; 31 | 1 / 1 |
| K10 P1 spread | 4.7 | +0.6 | +12.4 | +2.8 | +7.3 | +5.8 | +3.5 | 31.5 / 17.5 | 97 ; 29 | 1 / 1 |
| K10 P1 T3 G3 spread | 4.7 | +3.1 | +14.9 | +1.1 | +4.8 | +3.6 | +5.5 | 23.5 / 19 | 87 ; 32 | 1 / 1 |
| K6 P1 G3 | 2.9 | +4.3 | +5.6 | +26.8 | +9.9 | +15.4 | -3.3 | 23.5 / 9 | 74 ; 19 | 1 / 1 |
| K16 P1 | 7.2 | +2.4 | +9.5 | +11.7 | -5.6 | -0.6 | +0.5 | 47 / 32.5 | 78 ; 27 | 1 / 1 |

## Risk detail, 2026-27 (today's table)

| variant | slips | units | 90% day-block ROI | diff vs uncapped same K, 90% | streak | drought d | ROI w/o best 3 / 5 days |
|---|---|---|---|---|---|---|---|
| v1 | 266 | +26.5 | -3.8, +23.8 | - | 5 | 17 | +2.2 / -2.3 |
| K10 P1 | 270 | +25.5 | -5.1, +23.8 | -6.7, +6.0 | 5 | 31 | +2.7 / -1.6 |
| K10 P1 G3 | 270 | +27.5 | -3.4, +24.1 | -7.1, +7.7 | 4 | 23 | +3.5 / -0.8 |
| K10 P1 T3 G2 | 241 | +36.0 | +5.0, +25.8 | -7.0, +17.2 | 4 | 18 | +6.6 / +1.9 |
| K6 P1 G3 | 172 | +26.5 | +1.1, +29.6 | -7.0, +10.7 (vs K6) | 3 | 22 | +2.5 / -3.2 |

## Reading
- Player cap 1 at K10: no measurable ROI cost or gain; 2025-26 drawdown 49u -> 37u (29u with game cap 3). Longest losing streak can be
  longer (P1 G3: 11 days in 2025-26 vs 6 for v1).
- Team cap 1 costs: about 5-8 ROI points in both seasons (90% ranges still include zero).
- Spread pairing: better in 2025-26, worse in 2024-25 and 2026-27: no consistent effect.
- Only 59 playing days in 2026-27 (189 in 2025-26) and 480 correlated variants: differences of a few ROI points are noise. Any variant picked from the grid as
  "best" is selected after the fact. 307 of 480 are positive in both 2025-26 and 2026-27.
- Era table: 2025-26 is about break-even and 2024-25 negative for v1 and the capped forms.
- Inherited, not re-verified: historical multipliers, model ranks, team assignment, leg availability at placing time. No leg pulls simulated.
