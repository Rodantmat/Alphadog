# ADDENDUM65 (2026-12-20 Bogota) - Phase 6 cross-app mix, exposure caps, robustness
Scripts: nba/research_mix.py (shared per-day player/team exposure across apps), nba/research_portfolio.py (single app, PCAP/TCAP, DUMP daily profits, SKIPOLD, DERIVE).
Mix since 2025-07-01, 1u/slip, buckets trained on older+last: UD 0.58 Flex4 N6 + PP 0.54 Flex4 N6 + Sleeper-derived 0.54 Flex4 N6:
- no caps: 16.0 slips/day ROI +1.4% DD 219u since-Nov-7 -13.3%; xpcap4/xtcap6: 15.0/day +3.8% DD 128u since-Nov-7 -11.9%.
- 4 strategies N10 each, caps 5/8: 29.1/day -0.1% DD 261u since-Nov-7 -7.4%.
Daily corr: UD~PP ~0 (-0.03..0.02); Sleeper-derived~UD 0.45 (same legs: one source, not two).
CAP SENSITIVITY: PP 0.54 Flex4 N6 solo +11.2% at player cap 3, +1.4% at cap 4, -7.0% uncapped; UD +19.1%/+16.8%/+11.2%. Earlier solo PP positive result is NOT robust. Treat as unconfirmed.
Signals: starter-role change (started 1 of last 2) Over +2..4 pts both seasons (n~300/season) weak, logged not adopted. Rest, minutes trend, spread, totals, teammates-out (injury_asof_pick), referee crew: see ADDENDUM64 + this; none stable.
Nothing certified. Open: real payouts for Sleeper/Fliff/Betr structures; as-of referee tendency; line-level (not only bucket-level) ROI bands; robustness grid over caps for each candidate.
