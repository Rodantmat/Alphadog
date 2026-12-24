#!/usr/bin/env python3
"""X2 Betr: break-even and ROI under the two payout tables seen (research only). Pure Python: no network, no DB, no login.
Evidence: nba/research/X2_BETR_CERT.md. Hit rates are the pooled top-5 Under numbers of X2_FINAL_R1.md; legs are assumed independent."""
# A = standard table (quotes with any MORE pick; app screen 2026-12-22 PT also for all-LESS)
# B = all-LESS table quoted by Betr's pricing query 2026-10-18 .. 10-26 (the only reduced table ever seen)
A = {"perfect": {2: {2: 3}, 3: {3: 6}, 4: {4: 10}, 5: {5: 20}, 6: {6: 35}},
     "flex": {2: {2: 2, 1: .5}, 3: {3: 3, 2: 1}, 4: {4: 6, 3: 1.5}, 5: {5: 10, 4: 2, 3: .4}, 6: {6: 20, 5: 1.5, 4: 1}}}
B = {"perfect": {2: {2: 2.75}, 3: {3: 5.5}, 4: {4: 9}, 5: {5: 18}, 6: {6: 31.5}},
     "flex": {2: {2: 1.75, 1: .5}, 3: {3: 2.75, 2: 1}, 4: {4: 5.5, 3: 1.25}, 5: {5: 9, 4: 1.75, 3: .25},
              6: {6: 18, 5: 1.25, 4: 1}}}


def ev(tiers, ps):
    """expected return (multiple of stake) for independent legs with hit probabilities ps."""
    d = [1.0]
    for p in ps:
        n = [0.0] * (len(d) + 1)
        for k, v in enumerate(d):
            n[k] += v * (1 - p)
            n[k + 1] += v * p
        d = n
    return sum(d[k] * m for k, m in tiers.items())


def breakeven(tiers, n):
    lo, hi = 0.0, 1.0
    for _ in range(60):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if ev(tiers, [m] * n) < 1 else (lo, m)
    return lo


def main():
    for s in ("perfect", "flex"):
        for n in range(2, 7):
            row = [f"{s:<7} {n}", f"BE A {100 * breakeven(A[s][n], n):.2f} B {100 * breakeven(B[s][n], n):.2f}"]
            for pu in (.5774, .6077):
                row.append(f"p{pu}: A {100 * (ev(A[s][n], [pu] * n) - 1):+.1f} B {100 * (ev(B[s][n], [pu] * n) - 1):+.1f}")
            for pu, po in ((.5774, .5593), (.6077, .5577), (.5774, .50)):
                row.append(f"mix({pu},{po}) {100 * (ev(A[s][n], [pu] * (n - 1) + [po]) - 1):+.1f}")
            print(" | ".join(row))


if __name__ == "__main__":
    main()
