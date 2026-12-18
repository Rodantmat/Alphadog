# Addendum 20 / research round 9 (2026-12-18 ~15:05 Bogota)
Sources: statz.ai rebounds guide (pace biggest driver, then opponent rebounding rate, injuries/rotation, minutes/role, blowout risk; no numbers for blowouts); RotoWire 2017 (44 players >=7 rpg: missed-shot volume effect small, ~+1 reb vs top-miss teams for top-20 rebounders; rebound% matters more).
New as-of signals (research_sigranks3.py): sg_game_miss, sg_opp_miss, sg_team_miss, sg_blow, sg_opp_rbpct (+ *_lo). Stacks: Under x {rebounds, pra, pts_reb, reb_ast, assists, points} x signal top10/40/160 -> hit_rate_est top M (1,2), distinct teams, Power.
Filter: positive in last AND older with >=100 days each.
- PrizePicks: 0 of 50 rows pass.
- Underdog (regular, EQUIV): 17 of 50 rows pass but all are weak: best Under assists sg_opp_rbpct_lo top10 M2 Pw +9.0% (cur_post -30.0%/20d), Under points sg_opp_rbpct top10 M2 +8.1% (cur_post 0.0%, cur_pre +64.7%/17d); other assists rows Pw +1..+2% with cur_post -30%. No rebounds row passes.
Verdict: no new robust signal; nothing added to the watch list beyond Under points sg_opp_rbpct top10 (WATCH, +8.1%). The only candidate remains UD Under rebounds opp_b2b/rest_gap (addenda 15-19). Pace (sg_opp_pace) was already tested in round 6.
