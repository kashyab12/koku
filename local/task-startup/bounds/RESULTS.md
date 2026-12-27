# Paired startup experiment

Median / nearest-rank p95, in µs except counts (#). Failure costs appear separately.

## featherpad

- cua verified 0/6
  - 1 at launch (no accessible window)
  - 5 at action (foreground_unavailable)
  - Failed total 1617655.5 / 5149711
  - Failed cpu 440510 / 4401808
  - Failed calls 3 / 3
- mako verified 6/6
- ready verified 6/6

All completed first observations, including later failures.

| Arm | n | Observe | Trees (#) | Calls (#) | Through first observe |
|---|---:|---:|---:|---:|---:|
| cua | 5 | 140814 / 375994 | 1 / 1 | 1 / 1 | 376800 / 972694 |
| mako | 6 | 95980 / 111266 | 1 / 1 | 2 / 2 | 244595.5 / 1257892 |
| ready | 6 | 94627.5 / 103135 | 1 / 1 | 2 / 2 | 285731.5 / 439945 |

Verified sessions only.

| Interval | CUA | Stock | Ready |
|---|---:|---:|---:|
| Setup through launch | — | 148133.5 / 1150940 | 189186 / 342370 |
| Setup CPU | — | 94360.5 / 1024755 | 90614.5 / 252483 |
| First observe | — | 95980 / 111266 | 94627.5 / 103135 |
| First trees (#) | — | 1 / 1 | 1 / 1 |
| First observe calls (#) | — | 2 / 2 | 2 / 2 |
| Through first observe | — | 244595.5 / 1257892 | 285731.5 / 439945 |
| Route | — | 507176 / 817727 | 482194.5 / 974484 |
| Route driver CPU | — | 75000 / 240000 | 70000 / 210000 |
| Priority | — | 468305.5 / 905076 | 545674.5 / 966889 |
| Reopen | — | 187788 / 376565 | 335016.5 / 581947 |
| Total | — | 1525329.5 / 3489366 | 1780030.5 / 2929622 |
| CPU | — | 720380 / 2307794 | 868468 / 1824750 |
| Trees (#) | — | 6 / 6 | 6 / 6 |
| Waits (#) | — | 6 / 6 | 6 / 6 |
| Driver calls (#) | — | 25 / 25 | 25 / 25 |

- mako / ready First observe 1.0317 / 1.1768 ×
- mako / ready Through first observe 0.9204 / 4.1345 ×
- mako / ready Route 1.01325 / 1.1398 ×
- mako / ready Total 0.95945 / 1.2129 ×
- mako / ready CPU 0.92165 / 1.2647 ×
- cua / ready withheld

## pluma

- cua verified 6/6
- mako verified 3/6
  - 2 at action (RUN stale)
  - 1 at bind (RuntimeError)
  - Failed total 2726676 / 3896990
  - Failed cpu 1915733 / 2310695
  - Failed calls 22 / 23
- ready verified 2/6
  - 4 at action (RUN stale)
  - Failed total 2280542 / 2859162
  - Failed cpu 1239829.5 / 1876912
  - Failed calls 29 / 31

All completed first observations, including later failures.

| Arm | n | Observe | Trees (#) | Calls (#) | Through first observe |
|---|---:|---:|---:|---:|---:|
| cua | 6 | 134315 / 274501 | 1 / 1 | 1 / 1 | 625093.5 / 841193 |
| mako | 6 | 688646 / 848995 | 4 / 5 | 14.5 / 22 | 1036905.5 / 1125132 |
| ready | 6 | 907328 / 1044262 | 4 / 4 | 14 / 14 | 1148741 / 1594704 |

Verified sessions only.

| Interval | CUA | Stock | Ready |
|---|---:|---:|---:|
| Setup through launch | 440693 / 735500 | 259677 / 306749 | 322990 / 410253 |
| Setup CPU | 359308.5 / 552855 | 217401 / 271951 | 262757 / 349165 |
| First observe | 134315 / 274501 | 809669 / 848995 | 814111 / 900667 |
| First trees (#) | 1 / 1 | 5 / 5 | 4 / 4 |
| First observe calls (#) | 1 / 1 | 22 / 22 | 14 / 14 |
| Through first observe | 625093.5 / 841193 | 1037857 / 1125132 | 1148682.5 / 1158154 |
| Route | 772434 / 2002504 | 1437106 / 1512706 | 1602181 / 1757713 |
| Route driver CPU | 225000 / 500000 | 350000 / 360000 | 470000 / 610000 |
| Priority | 871666 / 2732404 | 1031340 / 1268427 | 897337.5 / 979664 |
| Reopen | 198876.5 / 659840 | 283911 / 315162 | 265599.5 / 367847 |
| Total | 2263103 / 5612517 | 3045880 / 3138719 | 3102549.5 / 3531641 |
| CPU | 1533630.5 / 3805410 | 1677828 / 1876259 | 1888857.5 / 2395379 |
| Trees (#) | 6 / 6 | 11 / 14 | 9.5 / 10 |
| Waits (#) | 0 / 0 | 24 / 33 | 16 / 17 |
| Driver calls (#) | 13 / 13 | 48 / 60 | 38.5 / 40 |

- mako / ready withheld
- cua / ready withheld
