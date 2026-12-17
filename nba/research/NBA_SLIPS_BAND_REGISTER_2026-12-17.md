# NBA slips - band register (phase 1A/1B interim) 2026-12-17

Filter: n>=100 legs, ROI>=+3%, positive without the 5 best days, every season with >=15 legs positive. Leg metric won*mult-1 on real board legs. Bands are CLUES for layering (phase 2), not strategies. Fliff/Sleeper/Betr: current season only (~30 days) => small samples.

## Underdog / baseline: 2164 bands >= -3%, 140 robust (45 distinct)
| line type | side | prop | rank | band | n | hit | mult | ROI | seasons | w/o 5 best |
|---|---|---|---|---|---|---|---|---|---|---|
| lower_payout | Over | double_double | edge_hp_be | top2 | 108 | 75.0% | 1.79 | +33.9% | [34.0] | +26.7% |
| lower_payout | Over | double_double | hit_rate_d | top2 | 106 | 74.5% | 1.79 | +33.1% | [33.0] | +25.7% |
| higher_payout | Under | steals | edge_hp_be | r7-10 | 112 | 52.7% | 2.30 | +19.3% | [19.0] | +0.4% |
| higher_payout | Under | steals | hp_x_mult | r7-10 | 112 | 52.7% | 2.23 | +15.6% | [16.0] | +0.4% |
| lower_payout | Over | double_double | edge_hp_be | r1-3 | 162 | 64.2% | 1.79 | +14.6% | [15.0] | +7.4% |
| lower_payout | Over | double_double | edge_hp_be | top3 | 162 | 64.2% | 1.79 | +14.6% | [15.0] | +7.4% |
| lower_payout | Over | double_double | hit_rate_d | r1-3 | 159 | 63.5% | 1.79 | +13.4% | [13.0] | +6.0% |
| lower_payout | Over | double_double | hit_rate_d | top3 | 159 | 63.5% | 1.79 | +13.4% | [13.0] | +6.0% |
| lower_payout | Under | points_q1 | edge_hre_be | r4-6 | 105 | 69.5% | 1.62 | +12.8% | [13.0] | +2.9% |
| lower_payout | Under | points_q1 | score_roi | r4-6 | 105 | 69.5% | 1.62 | +12.6% | [13.0] | +3.0% |
| lower_payout | Under | points_q1 | hp_x_mult | r4-6 | 105 | 69.5% | 1.62 | +12.5% | [12.0] | +2.8% |
| lower_payout | Under | points_q1 | roi_floor | r4-6 | 105 | 69.5% | 1.61 | +12.2% | [12.0] | +2.6% |
| lower_payout | Under | points_q1 | edge_hp_be | r4-6 | 105 | 68.6% | 1.62 | +11.2% | [11.0] | +1.4% |
| lower_payout | Under | stocks | roi_floor | top1 | 209 | 64.6% | 1.73 | +11.0% | [13.0, 4.0] | +9.1% |
| lower_payout | Under | stocks | hp_x_mult | top1 | 209 | 64.1% | 1.73 | +10.9% | [13.0, 3.0] | +9.0% |

## Sleeper / baseline: 751 bands >= -3%, 10 robust (10 distinct)
| line type | side | prop | rank | band | n | hit | mult | ROI | seasons | w/o 5 best |
|---|---|---|---|---|---|---|---|---|---|---|
| regular | Under | fantasy_score | score_roi | r4-6 | 102 | 65.7% | 1.78 | +16.9% | [17.0] | +5.2% |
| regular | Under | ALL | roi | r11-15 | 256 | 66.0% | 1.76 | +14.0% | [14.0] | +5.5% |
| regular | Under | stocks | edge_hp_be | r4-6 | 136 | 58.8% | 1.93 | +13.5% | [14.0] | +1.7% |
| regular | Under | fantasy_score | hp_x_mult | r4-6 | 102 | 63.7% | 1.78 | +13.3% | [13.0] | +1.8% |
| regular | Under | points_q1 | sample_n | r7-10 | 150 | 64.0% | 1.78 | +12.8% | [13.0] | +2.5% |
| regular | Under | points_q1 | roi | r4-6 | 114 | 64.0% | 1.76 | +12.3% | [12.0] | +1.4% |
| regular | Under | ALL | roi_floor | r11-15 | 256 | 64.8% | 1.71 | +8.2% | [8.0] | +2.3% |
| regular | Under | ALL | hit_prob | r7-10 | 209 | 74.2% | 1.47 | +7.7% | [8.0] | +2.1% |
| regular | Under | points_q1 | sample_n | r11-15 | 181 | 60.8% | 1.79 | +7.7% | [8.0] | +0.5% |
| regular | Under | ALL | score_certified | r7-10 | 209 | 73.7% | 1.47 | +7.0% | [7.0] | +1.4% |

## Fliff / baseline: 1771 bands >= -3%, 39 robust (34 distinct)
| line type | side | prop | rank | band | n | hit | mult | ROI | seasons | w/o 5 best |
|---|---|---|---|---|---|---|---|---|---|---|
| regular | Under | steals | score_roi | r1-3 | 144 | 61.1% | 1.92 | +13.9% | [14.0] | +0.5% |
| regular | Under | steals | score_roi | top3 | 144 | 61.1% | 1.92 | +13.9% | [14.0] | +0.5% |
| regular | Under | steals | roi_floor | r4-6 | 144 | 65.3% | 1.86 | +12.5% | [13.0] | -0.0% |
| regular | Under | stocks | hit_rate_d | r11-15 | 180 | 63.3% | 1.78 | +12.2% | [12.0] | +2.6% |
| regular | Under | steals | roi_floor | top5 | 240 | 58.3% | 2.04 | +12.1% | [12.0] | +1.4% |
| regular | Under | rebounds_q1 | hp_x_mult | r11-15 | 141 | 64.5% | 1.77 | +11.6% | [12.0] | +2.3% |
| regular | Under | pra | roi | r4-6 | 144 | 62.5% | 1.78 | +11.3% | [11.0] | +2.6% |
| regular | Under | steals | roi | top5 | 240 | 55.8% | 2.11 | +11.3% | [11.0] | +0.6% |
| regular | Under | pra | roi_floor | r4-6 | 144 | 62.5% | 1.78 | +11.2% | [11.0] | +2.7% |
| regular | Under | ALL | hp_x_mult | top5 | 270 | 55.9% | 2.04 | +11.1% | [11.0] | +2.6% |
| regular | Under | threes_made | roi | r7-10 | 192 | 61.5% | 1.84 | +10.7% | [11.0] | +1.6% |
| regular | Under | ALL | score_roi | r11-15 | 270 | 78.1% | 1.49 | +10.5% | [10.0] | +4.0% |
| regular | Under | ALL | roi_floor | r11-15 | 270 | 69.3% | 1.68 | +10.2% | [10.0] | +3.1% |
| regular | Under | blocks | hit_rate_d | r1-3 | 141 | 73.0% | 1.53 | +10.0% | [10.0] | +2.8% |
| regular | Under | blocks | hit_rate_d | top3 | 141 | 73.0% | 1.53 | +10.0% | [10.0] | +2.8% |

## Betr / baseline: 380 bands >= -3%, 12 robust (4 distinct)
| line type | side | prop | rank | band | n | hit | mult | ROI | seasons | w/o 5 best |
|---|---|---|---|---|---|---|---|---|---|---|
| regular | Under | ALL | edge_hp_be | r1-3 | 129 | 62.0% | 1.77 | +9.5% | [9.0] | +0.6% |
| regular | Under | ALL | edge_hp_be | top3 | 129 | 62.0% | 1.77 | +9.5% | [9.0] | +0.6% |
| regular | Under | pts_ast | books_chance | r1-3 | 129 | 62.0% | 1.77 | +9.5% | [9.0] | +0.6% |
| regular | Under | pts_ast | books_chance | top3 | 129 | 62.0% | 1.77 | +9.5% | [9.0] | +0.6% |

## Betr / trailing: 341 bands >= -3%, 2 robust (2 distinct)
| line type | side | prop | rank | band | n | hit | mult | ROI | seasons | w/o 5 best |
|---|---|---|---|---|---|---|---|---|---|---|
| regular | Under | pts_reb | n_on_board | r4-6 | 129 | 62.8% | 1.77 | +10.8% | [11.0] | +1.9% |
| regular | Under | rebounds | shr60 | r4-6 | 126 | 61.9% | 1.77 | +9.3% | [9.0] | +0.2% |

## Underdog / trailing: 1432 bands >= -3%, 45 robust (43 distinct)
| line type | side | prop | rank | band | n | hit | mult | ROI | seasons | w/o 5 best |
|---|---|---|---|---|---|---|---|---|---|---|
| lower_payout | Over | double_double | shr30 | top2 | 104 | 70.2% | 1.79 | +25.3% | [25.0] | +17.8% |
| lower_payout | Over | double_double | shr10 | top2 | 104 | 69.2% | 1.79 | +23.6% | [24.0] | +16.1% |
| regular | Under | steals | trAll | r4-6 | 115 | 66.1% | 1.79 | +18.0% | [29.0, 10.0] | +7.8% |
| lower_payout | Over | double_double | tr10 | r1-3 | 110 | 65.5% | 1.79 | +16.9% | [17.0] | +6.2% |
| lower_payout | Over | double_double | tr10 | top3 | 110 | 65.5% | 1.79 | +16.9% | [17.0] | +6.2% |
| lower_payout | Over | double_double | tr5 | r1-3 | 135 | 65.2% | 1.79 | +16.4% | [16.0] | +7.7% |
| lower_payout | Over | double_double | tr5 | top3 | 135 | 65.2% | 1.79 | +16.4% | [16.0] | +7.7% |
| regular | Under | steals | shr10 | r4-6 | 126 | 64.3% | 1.79 | +14.8% | [28.0, 3.0] | +5.4% |
| regular | Under | points_q1 | trAll | r1-3 | 110 | 62.7% | 1.79 | +12.0% | [12.0] | +1.3% |
| regular | Under | points_q1 | trAll | top3 | 110 | 62.7% | 1.79 | +12.0% | [12.0] | +1.3% |
| lower_payout | Under | points_q1 | tr40 | r4-6 | 105 | 69.5% | 1.62 | +11.9% | [12.0] | +2.7% |
| lower_payout | Under | points_h1 | tr20 | top5 | 132 | 69.7% | 1.60 | +11.3% | [11.0] | +0.3% |
| lower_payout | Over | double_double | shr60 | r1-3 | 156 | 62.2% | 1.79 | +11.0% | [11.0] | +3.5% |
| lower_payout | Over | double_double | shr60 | top3 | 156 | 62.2% | 1.79 | +11.0% | [11.0] | +3.5% |
| regular | Under | points_q1 | shr10 | r1-3 | 111 | 62.2% | 1.79 | +11.0% | [11.0] | +0.4% |

## Sleeper / form/minutes/rest: 649 bands >= -3%, 13 robust (13 distinct)
| line type | side | prop | rank | band | n | hit | mult | ROI | seasons | w/o 5 best |
|---|---|---|---|---|---|---|---|---|---|---|
| regular | Under | stocks | rate40 | r4-6 | 136 | 69.1% | 1.65 | +13.7% | [14.0] | +4.7% |
| regular | Under | reb_ast | rate40 | r4-6 | 144 | 63.9% | 1.76 | +11.7% | [12.0] | +3.1% |
| regular | Under | ALL | gap10 | r4-6 | 147 | 61.9% | 1.77 | +9.6% | [10.0] | +1.3% |
| regular | Under | points | rest | r4-6 | 144 | 61.8% | 1.78 | +9.6% | [10.0] | +1.1% |
| regular | Under | reb_ast | min_l10 | top5 | 240 | 61.7% | 1.78 | +9.6% | [10.0] | +2.3% |
| regular | Under | blocks | rate40 | r4-6 | 142 | 67.6% | 1.65 | +9.0% | [9.0] | +0.7% |
| regular | Under | double_double | min_delta | top2 | 108 | 72.2% | 1.60 | +8.5% | [9.0] | +0.4% |
| regular | Under | steals | rate20 | r1-3 | 144 | 75.7% | 1.44 | +8.5% | [8.0] | +3.1% |
| regular | Under | steals | rate20 | top3 | 144 | 75.7% | 1.44 | +8.5% | [8.0] | +3.1% |
| regular | Under | pts_reb | rate20 | r11-15 | 240 | 61.3% | 1.77 | +8.3% | [8.0] | +1.7% |
| regular | Under | points_q1 | min_stab | r11-15 | 181 | 60.2% | 1.78 | +6.8% | [7.0] | +0.5% |
| regular | Under | stocks | rate40 | top8 | 367 | 65.9% | 1.63 | +6.8% | [7.0] | +0.2% |
| regular | Under | blocks | rate40 | top5 | 239 | 69.5% | 1.56 | +6.5% | [7.0] | +1.1% |

## Sleeper / consensus: 241 bands >= -3%, 4 robust (4 distinct)
| line type | side | prop | rank | band | n | hit | mult | ROI | seasons | w/o 5 best |
|---|---|---|---|---|---|---|---|---|---|---|
| regular | Under | pts_ast | cons_books | r11-15 | 202 | 62.9% | 1.78 | +12.2% | [12.0] | +4.2% |
| regular | Under | blocks | cons_p | r1-3 | 116 | 74.1% | 1.53 | +11.6% | [12.0] | +2.8% |
| regular | Under | blocks | cons_p | top3 | 116 | 74.1% | 1.53 | +11.6% | [12.0] | +2.8% |
| regular | Under | blocks | cons_p | top8 | 234 | 66.7% | 1.67 | +7.7% | [8.0] | +1.0% |

## Fliff / form/minutes/rest: 1326 bands >= -3%, 37 robust (37 distinct)
| line type | side | prop | rank | band | n | hit | mult | ROI | seasons | w/o 5 best |
|---|---|---|---|---|---|---|---|---|---|---|
| regular | Under | stocks | rate40 | r4-6 | 136 | 69.1% | 1.70 | +17.1% | [17.0] | +7.5% |
| regular | Under | points | rest | r4-6 | 144 | 62.5% | 1.83 | +14.1% | [14.0] | +5.0% |
| regular | Under | reb_ast | rate40 | r4-6 | 144 | 63.2% | 1.81 | +13.9% | [14.0] | +4.7% |
| regular | Under | rebounds_q1 | rest | r1-3 | 106 | 65.1% | 1.77 | +13.0% | [13.0] | +0.7% |
| regular | Under | rebounds_q1 | rest | top3 | 106 | 65.1% | 1.77 | +13.0% | [13.0] | +0.7% |
| regular | Under | rebounds_q1 | min_l10 | r1-3 | 106 | 64.2% | 1.79 | +12.9% | [13.0] | +0.9% |
| regular | Under | rebounds_q1 | min_l10 | top3 | 106 | 64.2% | 1.79 | +12.9% | [13.0] | +0.9% |
| regular | Under | reb_ast | min_l10 | top5 | 240 | 61.7% | 1.84 | +12.7% | [13.0] | +4.9% |
| regular | Under | steals | rate20 | r1-3 | 144 | 75.7% | 1.49 | +11.8% | [12.0] | +5.9% |
| regular | Under | steals | rate20 | top3 | 144 | 75.7% | 1.49 | +11.8% | [12.0] | +5.9% |
| regular | Under | blocks | min_delta | r7-10 | 184 | 58.7% | 1.94 | +11.7% | [12.0] | +1.9% |
| regular | Under | points | min_delta | r4-6 | 144 | 61.1% | 1.83 | +11.7% | [12.0] | +2.6% |
| regular | Under | pts_reb | gap_sea | r4-6 | 144 | 61.1% | 1.82 | +11.4% | [11.0] | +2.5% |
| regular | Under | pts_reb | min_delta | r7-10 | 192 | 60.4% | 1.84 | +11.1% | [11.0] | +2.3% |
| regular | Under | blocks | rate40 | top5 | 239 | 70.3% | 1.60 | +10.8% | [11.0] | +5.1% |

## Fliff / consensus: 400 bands >= -3%, 20 robust (20 distinct)
| line type | side | prop | rank | band | n | hit | mult | ROI | seasons | w/o 5 best |
|---|---|---|---|---|---|---|---|---|---|---|
| regular | Under | blocks | cons_p | r1-3 | 116 | 74.1% | 1.58 | +15.3% | [15.0] | +5.8% |
| regular | Under | blocks | cons_p | top3 | 116 | 74.1% | 1.58 | +15.3% | [15.0] | +5.8% |
| regular | Under | pts_reb | cons_edge | r4-6 | 138 | 62.3% | 1.85 | +15.3% | [15.0] | +5.8% |
| regular | Under | pts_ast | cons_books | r11-15 | 202 | 62.4% | 1.83 | +14.5% | [14.0] | +5.9% |
| regular | Under | points | cons_gap | r4-6 | 141 | 61.0% | 1.85 | +13.3% | [13.0] | +3.5% |
| regular | Under | blocks | cons_gap | top5 | 172 | 66.3% | 1.74 | +12.7% | [13.0] | +2.3% |
| regular | Under | blocks | cons_books | r1-3 | 116 | 65.5% | 1.77 | +12.0% | [12.0] | +1.2% |
| regular | Under | blocks | cons_books | top3 | 116 | 65.5% | 1.77 | +12.0% | [12.0] | +1.2% |
| regular | Under | steals | cons_books | r1-3 | 124 | 66.9% | 1.73 | +11.9% | [12.0] | +2.5% |
| regular | Under | steals | cons_books | top3 | 124 | 66.9% | 1.73 | +11.9% | [12.0] | +2.5% |
| regular | Under | blocks | cons_gap | top8 | 234 | 64.5% | 1.79 | +11.7% | [12.0] | +1.9% |
| regular | Under | blocks | cons_p | top8 | 234 | 66.7% | 1.73 | +11.4% | [11.0] | +4.0% |
| regular | Under | blocks | cons_p | top5 | 172 | 69.2% | 1.64 | +10.6% | [11.0] | +1.8% |
| regular | Under | blocks | cons_books | top5 | 172 | 62.8% | 1.82 | +10.5% | [10.0] | +0.4% |
| regular | Under | threes_made | cons_p | r11-15 | 214 | 66.4% | 1.63 | +7.7% | [8.0] | +0.7% |

## Underdog / form/minutes/rest: 1331 bands >= -3%, 63 robust (52 distinct)
| line type | side | prop | rank | band | n | hit | mult | ROI | seasons | w/o 5 best |
|---|---|---|---|---|---|---|---|---|---|---|
| lower_payout | Under | points_q1 | min_l10 | r4-6 | 105 | 70.5% | 1.61 | +13.6% | [14.0] | +4.2% |
| lower_payout | Under | turnovers | min_stab | top1 | 110 | 62.7% | 1.79 | +12.0% | [12.0] | +8.4% |
| higher_payout | Under | reb_ast | rate10 | top1 | 260 | 59.6% | 1.87 | +11.5% | [12.0, 5.0] | +9.5% |
| lower_payout | Under | stocks | gap_sea | top1 | 209 | 69.4% | 1.64 | +11.0% | [13.0, 4.0] | +9.1% |
| regular | Under | stocks | min_stab | r4-6 | 103 | 62.1% | 1.79 | +11.0% | [11.0] | +1.0% |
| lower_payout | Under | turnovers | gap5 | r1-3 | 291 | 61.2% | 1.79 | +9.2% | [9.0] | +5.2% |
| lower_payout | Under | turnovers | gap5 | top3 | 291 | 61.2% | 1.79 | +9.2% | [9.0] | +5.2% |
| higher_payout | Under | reb_ast | gap5 | top1 | 260 | 58.1% | 1.88 | +8.8% | [5.0, 26.0] | +6.7% |
| lower_payout | Under | turnovers | min_stab | top2 | 206 | 60.7% | 1.79 | +8.4% | [8.0] | +4.5% |
| lower_payout | Under | turnovers | gap10 | r1-3 | 291 | 60.5% | 1.79 | +8.0% | [8.0] | +4.0% |
| lower_payout | Under | turnovers | gap10 | top3 | 291 | 60.5% | 1.79 | +8.0% | [8.0] | +4.0% |
| regular | Under | blocks | min_delta | top1 | 129 | 60.5% | 1.79 | +8.0% | [10.0] | +4.9% |
| lower_payout | Under | stocks | gapz10 | top1 | 209 | 67.5% | 1.64 | +7.9% | [9.0, 5.0] | +6.0% |
| regular | Under | stocks | min_delta | top1 | 194 | 60.3% | 1.79 | +7.7% | [7.0, 19.0] | +5.7% |
| higher_payout | Under | reb_ast | gapz10 | top1 | 260 | 57.3% | 1.87 | +7.6% | [5.0, 15.0] | +5.4% |

## Underdog / consensus: 330 bands >= -3%, 6 robust (6 distinct)
| line type | side | prop | rank | band | n | hit | mult | ROI | seasons | w/o 5 best |
|---|---|---|---|---|---|---|---|---|---|---|
| higher_payout | Under | reb_ast | cons_books | top1 | 256 | 58.2% | 1.87 | +8.8% | [7.0, 26.0] | +6.8% |
| lower_payout | Under | rebounds | cons_edge | top1 | 472 | 64.6% | 1.67 | +7.5% | [14.0, 2.0, 5.0] | +6.7% |
| lower_payout | Under | stocks | cons_books | top1 | 126 | 59.5% | 1.76 | +5.2% | [8.0] | +2.1% |
| regular | Under | blocks | cons_gap | top1 | 104 | 58.7% | 1.79 | +4.7% | [9.0] | +1.0% |
| lower_payout | Under | blocks | cons_books | top1 | 133 | 62.4% | 1.69 | +4.0% | [1.0, 13.0] | +1.1% |
| regular | Under | threes_made | cons_books | r4-6 | 418 | 57.7% | 1.79 | +3.0% | [2.0] | +0.1% |
