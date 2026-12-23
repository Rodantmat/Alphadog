# X2 Fliff payout read, 2026-12-23 about 01:35-01:50 Bogota

Source: the Fliff web app (sports.getfliff.com, Pick'Em, NBA, Points), logged-in account, Chrome on DESKTOP-ELPMOMG, driven through Claude in Chrome (one tab in this chat's own group). Cart quotes read; cart cleared after each slip; nothing submitted; balance $235.75 before and after. One slip: the "Max" quick-amount button was pressed by mistake (it fills the entry amount with the balance); the cart was cleared at once, nothing was submitted.

## 1. Different games, MORE side, legs 1.90, 1.75, 1.75, 1.85, 1.90, 1.80 (Mitchell 26.5, Alexander-Walker 22.5, Coby White 19.5, + one leg from three more games)
| picks | app quote | product of legs | floor to 2 decimals |
|---|---|---|---|
| 2 | 3.32x | 3.3250 | 3.32 |
| 3 | 5.81x | 5.8188 | 5.81 |
| 4 | 10.76x | 10.7647 | 10.76 |
| 5 | 20.45x | 20.4530 | 20.45 |
| 6 | 36.81x | 36.8153 | 36.81 |
Rule: payout = floor2(product of the leg multipliers). 5 of 5 exact.

## 2. Structure offered
The cart shows only "Max Payout, N/N correct". No Flex, SuperFlex or insured option appeared at 2 to 6 picks in this account (cash mode). Fliff Pick'Em is all-or-nothing here: there is no Flex structure to backtest.

## 3. Same game (all legs from one game), quote vs product
| game, legs | 2 picks | 3 picks | 4 picks |
|---|---|---|---|
| DET-ATL, mixed sides and teams (1.75, 1.75, 1.75, 1.80) | 2.76 vs 3.06 (0.90) | 4.31 vs 5.36 (0.80) | 6.91 vs 9.65 (0.72) |
| CHA-ORL, all MORE (1.75, 1.80, 1.80, 1.85) | not read | 5.17 vs 5.67 (0.91) | 9.44 vs 10.49 (0.90) |
| CHI-MIA, all LESS (1.75, 1.80, 1.75, 1.90) | 2.82 vs 3.15 (0.90) | 4.90 vs 5.51 (0.89) | 8.47 vs 10.47 (0.81) |
Same-game legs are paid below the product and the cut is not a constant (0.72 to 0.91 here). x2 backtests therefore use one leg per game on Fliff (exact rule); same-game Fliff slips are out unless the cut is mapped per pair.

## 4. Board observation
Per-leg multipliers on NBA Points main lines ranged 1.75x to 1.95x per side (pairs such as 1.90/1.75, 1.80/1.85).

## Still open
- Void/DNP handling on Fliff (no settled sample).
- Whether Fliff Coins mode shows other structures (not relevant for cash).
