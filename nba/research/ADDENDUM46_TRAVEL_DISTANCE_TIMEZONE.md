# Addendum 46 - Travel distance and timezone shift (2026-12-19, Phase 3, nothing certified)

Run 50477089968 (research_travel.py). UD/PP regular legs, previous game (<= 4 days earlier) arena to tonight's arena: distance (<400 / 400-1500 / 1500+ km) and timezone shift (east >= 2, west <= -2, none), 128 buckets with n >= 300, day-clustered t.

Result: essentially no positive edge. Only three buckets are >= 0 and all are noise: PP two_pointers_made Under tz_none +0.7 pts (n 719, t 0.44), UD stocks Under tz_none +0.7 (n 427, t 0.27), PP two_pointers_made Under km400-1500 +0.2 (n 340). UD Under rebounds: km<400 -6.9%, km400-1500 -3.1%, km1500+ -9.1% (t -3.29), tz_none -6.0%. Travel adds no standalone signal (the long-trip bucket is worse, the same direction as fatigue priors, but it is a negative bucket, not a bet).

Phase 3 conclusion (Addenda 9-46): all signal families that the stored data supports have been tested with multiple-testing control. The only open data gap is injury-report snapshots (not stored; logging them from P3 is a proposed, not implemented, pipeline change). No candidate is certified.
