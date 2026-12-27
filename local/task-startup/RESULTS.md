# Paired startup experiment

Median / nearest-rank p95, in µs except counts (#). Failure costs appear separately.

## featherpad

- cua verified 0/6
  - 6 at action (foreground_unavailable)
  - Failed total 1583492 / 1733895
  - Failed cpu 336826 / 497840
  - Failed calls 3 / 3
- mako verified 6/6
- ready verified 6/6

All completed first observations, including later failures.

| Arm | n | Observe | Trees (#) | Calls (#) | Through first observe |
|---|---:|---:|---:|---:|---:|
| cua | 6 | 234160 / 453660 | 1 / 1 | 1 / 1 | 495437 / 683650 |
| mako | 6 | 93864.5 / 100359 | 1 / 1 | 2 / 2 | 240924.5 / 275373 |
| ready | 6 | 95914.5 / 104357 | 1 / 1 | 2 / 2 | 293755.5 / 325988 |

Verified sessions only.

| Interval | CUA | Stock | Ready |
|---|---:|---:|---:|
| Setup through launch | — | 140735.5 / 172457 | 191880 / 226777 |
| Setup CPU | — | 86379.5 / 114000 | 100734 / 104223 |
| First observe | — | 93864.5 / 100359 | 95914.5 / 104357 |
| First trees (#) | — | 1 / 1 | 1 / 1 |
| First observe calls (#) | — | 2 / 2 | 2 / 2 |
| Through first observe | — | 240924.5 / 275373 | 293755.5 / 325988 |
| Route | — | 497175.5 / 556835 | 458935.5 / 534879 |
| Route driver CPU | — | 60000 / 80000 | 65000 / 70000 |
| Priority | — | 479770 / 542110 | 454409.5 / 531684 |
| Reopen | — | 201023 / 263818 | 166440.5 / 224576 |
| Total | — | 1403421.5 / 1735161 | 1361731 / 1416875 |
| CPU | — | 587283.5 / 636698 | 560260.5 / 665767 |
| Trees (#) | — | 6 / 6 | 6 / 6 |
| Waits (#) | — | 6 / 6 | 6 / 6 |
| Driver calls (#) | — | 25 / 25 | 25 / 25 |

- mako / ready First observe 0.97305 / 1.0622 ×
- mako / ready Through first observe 0.81955 / 1.0545 ×
- mako / ready Route 1.0231 / 1.2664 ×
- mako / ready Total 1.02545 / 1.3239 ×
- mako / ready CPU 0.9951 / 1.2909 ×
- cua / ready withheld

## pluma

- cua verified 6/6
- mako verified 3/6
  - 3 at action (RUN stale)
  - Failed total 2179999 / 2321221
  - Failed cpu 913295 / 1017518
  - Failed calls 48 / 49
- ready verified 3/6
  - 3 at action (RUN stale)
  - Failed total 1954232 / 2051844
  - Failed cpu 752226 / 906831
  - Failed calls 32 / 32

All completed first observations, including later failures.

| Arm | n | Observe | Trees (#) | Calls (#) | Through first observe |
|---|---:|---:|---:|---:|---:|
| cua | 6 | 86757.5 / 176324 | 1 / 1 | 1 / 1 | 369689 / 520731 |
| mako | 6 | 834083 / 868355 | 5 / 5 | 24 / 25 | 1032871 / 1089228 |
| ready | 6 | 694992 / 1055841 | 2 / 2 | 5 / 5 | 883135 / 1280323 |

Verified sessions only.

| Interval | CUA | Stock | Ready |
|---|---:|---:|---:|
| Setup through launch | 282192.5 / 354998 | 183780 / 237923 | 221886 / 239017 |
| Setup CPU | 192685 / 274961 | 164051 / 197130 | 184834 / 210115 |
| First observe | 86757.5 / 176324 | 846981 / 868355 | 738066 / 1055841 |
| First trees (#) | 1 / 1 | 5 / 5 | 2 / 2 |
| First observe calls (#) | 1 / 1 | 25 / 25 | 5 / 5 |
| Through first observe | 369689 / 520731 | 1053670 / 1089228 | 980641 / 1280323 |
| Route | 509308.5 / 664041 | 1451041 / 1558901 | 1286814 / 1639212 |
| Route driver CPU | 110000 / 140000 | 320000 / 350000 | 200000 / 380000 |
| Priority | 704392 / 753706 | 1204986 / 1215662 | 810599 / 833848 |
| Reopen | 155780 / 180432 | 170206 / 221931 | 188346 / 200767 |
| Total | 1694057 / 1920337 | 2909113 / 3243903 | 2521791 / 2844779 |
| CPU | 988170 / 1049188 | 1350163 / 1519995 | 1212835 / 1848003 |
| Trees (#) | 6 / 6 | 14 / 14 | 8 / 8 |
| Waits (#) | 0 / 0 | 35 / 37 | 10 / 10 |
| Driver calls (#) | 13 / 13 | 62 / 64 | 31 / 31 |

- mako / ready withheld
- cua / ready withheld
