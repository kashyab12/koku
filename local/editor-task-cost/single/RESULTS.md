# Verified editor sessions

Median / nearest-rank p95 in µs unless noted. Ratios above one favor client.

## featherpad

- cua verified 0/24
  - 24 at action, step 1 (foreground_unavailable)
  - Failed total 1380915 / 1800441
  - Failed cpu 306363.5 / 642988
  - Through first observation, including later failures (24) 322367 / 586865
- mako verified 23/24
  - 1 at launch, step 0 (no accessible window)
  - Failed total 4086743 / 4086743
  - Failed cpu 103455 / 103455
  - Through first observation, including later failures (23) 223490 / 371022
- client verified 24/24
  - Through first observation, including later failures (24) 138684.5 / 313992

Verified sessions only.

| Metric | CUA | Stock | Client |
|---|---:|---:|---:|
| Setup through launch | — | 127161 / 275013 | 125139.5 / 282372 |
| Setup CPU | — | 78927 / 210435 | 77093 / 159900 |
| First observe | — | 94613 / 96784 | 10725 / 26369 |
| First trees (#) | — | 1 / 1 | 1 / 1 |
| First observe calls (#) | — | 2 / 2 | 1 / 1 |
| Through first observe | — | 223490 / 371022 | 138684.5 / 313992 |
| Route | — | 422670 / 604224 | 174945 / 421698 |
| Route driver CPU | — | 60000 / 150000 | 50000 / 170000 |
| Priority | — | 445291 / 612413 | 174980.5 / 429651 |
| Reopen | — | 155092 / 301171 | 131464.5 / 294028 |
| Total | — | 1237364 / 2195729 | 651517 / 1547521 |
| CPU | — | 515611 / 1207625 | 485857 / 1203875 |
| Trees (#) | — | 6 / 6 | 6 / 6 |
| Waits (#) | — | 6 / 6 | 0 / 0 |
| Driver calls (#) | — | 25 / 25 | 19 / 19 |
| Policy startup | — | 7184 / 8047 | 7089.5 / 8318 |
| Driver startup | — | 230 / 1231 | 204.5 / 467 |
| Editor launch | — | 119337 / 231700 | 108730 / 252935 |
| Driver RSS (KiB) | — | 6232 / 6252 | 6236 / 6260 |
| Driver CPU | — | 130000 / 280000 | 110000 / 360000 |
| Tree (bytes) | — | 9128 / 9128 | 9128 / 9128 |
| Prompt (bytes) | — | 249 / 249 | 249 / 249 |
| Tool pipe (bytes) | — | 11734 / 11734 | 11350 / 11350 |
| Fifth observe | — | 93968 / 96770 | 10669.5 / 14329 |
| Fifth action | — | 48490 / 72978 | 41467 / 71202 |
| bind | — | 10135 / 14978 | 10655.5 / 32298 |
| observe | — | 568598 / 623377 | 65898 / 142758 |
| encode | — | 448 / 1087 | 355 / 518 |
| infer | — | 315 / 533 | 268 / 869 |
| ipc | — | 259 / 466 | 206 / 957 |
| action | — | 164096 / 350466 | 136463.5 / 282761 |
| verify | — | 129678 / 253943 | 135876 / 249286 |

- cua / client withheld (no verified pairs)
- mako / client first_done (23 matched pairs) 1.5644 / 2.1108 ×
- mako / client total (23 matched pairs) 1.8694 / 1.9398 ×
- mako / client cpu (23 matched pairs) 1.0559 / 1.1873 ×

## pluma

- cua verified 24/24
  - Through first observation, including later failures (24) 304791.5 / 571973
- mako verified 13/24
  - 10 at action, step 5 (RUN stale)
  - 1 at action, step 4 (RUN stale)
  - Failed total 2174214 / 2549800
  - Failed cpu 842871 / 1812750
  - Through first observation, including later failures (24) 1040775.5 / 1091198
- client verified 23/24
  - 1 at action, step 6 (RUN stale)
  - Failed total 1823415 / 1823415
  - Failed cpu 1154476 / 1154476
  - Through first observation, including later failures (24) 732162 / 802727

Verified sessions only.

| Metric | CUA | Stock | Client |
|---|---:|---:|---:|
| Setup through launch | 233770.5 / 392520 | 183222 / 454280 | 178068 / 342692 |
| Setup CPU | 164915.5 / 266662 | 156772 / 433074 | 153444 / 299887 |
| First observe | 72939.5 / 231246 | 865026 / 905447 | 547278 / 566041 |
| First trees (#) | 1 / 1 | 5 / 5 | 2 / 2 |
| First observe calls (#) | 1 / 1 | 25 / 25 | 89 / 120 |
| Through first observe | 304791.5 / 571973 | 1049930 / 1239694 | 731796 / 767078 |
| Route | 449183 / 769296 | 1354724 / 1604445 | 703423 / 743751 |
| Route driver CPU | 100000 / 220000 | 290000 / 480000 | 40000 / 100000 |
| Priority | 541911 / 1051879 | 1243607 / 1454911 | 407442 / 546463 |
| Reopen | 150310.5 / 462109 | 158067 / 216897 | 161789 / 185604 |
| Total | 1383434.5 / 2479482 | 2957617 / 3189425 | 1460472 / 1991177 |
| CPU | 868334 / 1810353 | 1328468 / 2057698 | 669392 / 1106229 |
| Trees (#) | 6 / 6 | 14 / 14 | 8 / 8 |
| Waits (#) | 0 / 0 | 36 / 39 | 89 / 120 |
| Driver calls (#) | 13 / 13 | 63 / 66 | 110 / 141 |
| Policy startup | 6907 / 7664 | 7096 / 8386 | 6955 / 15471 |
| Driver startup | 60954 / 112923 | 233 / 352 | 206 / 994 |
| Editor launch | 166085 / 272140 | 175632 / 446286 | 170639 / 322902 |
| Driver RSS (KiB) | 79776 / 82396 | 6312 / 6356 | 7804 / 7948 |
| Driver CPU | 210000 / 530000 | 630000 / 970000 | 100000 / 190000 |
| Tree (bytes) | 50924 / 50924 | 8020 / 8020 | 8020 / 8020 |
| Prompt (bytes) | 249 / 249 | 249 / 249 | 249 / 249 |
| Tool pipe (bytes) | 565971 / 567217 | 16916 / 17172 | 15986 / 17970 |
| Fifth observe | 159338.5 / 302091 | 780910 / 811305 | 10500 / 12949 |
| Fifth action | 4070.5 / 6363 | 116879 / 259423 | 38670 / 45465 |
| bind | 1569 / 3802 | 10179 / 25670 | 9680 / 12655 |
| observe | 838413 / 1458658 | 2073054 / 2158224 | 854928 / 885247 |
| encode | 761 / 2012 | 473 / 1270 | 382 / 617 |
| infer | 240 / 378 | 341 / 670 | 283 / 416 |
| ipc | 204.5 / 393 | 309 / 816 | 243 / 337 |
| action | 30351.5 / 64113 | 434619 / 805992 | 168261 / 323861 |
| verify | 106749.5 / 298155 | 78179 / 150752 | 73601 / 130525 |

- cua / client first_done (23 matched pairs) 0.4211 / 0.6476 ×
- cua / client total (23 matched pairs) 0.9511 / 1.1958 ×
- cua / client cpu (23 matched pairs) 1.2785 / 1.4063 ×
- mako / client first_done (13 matched pairs) 1.4055 / 1.5444 ×
- mako / client total (13 matched pairs) 1.9701 / 2.171 ×
- mako / client cpu (13 matched pairs) 1.9193 / 2.3173 ×
