# Verified editor sessions

Median / nearest-rank p95 in µs unless noted. Ratios above one favor client.

## featherpad

- cua verified 0/24
  - 24 at action, step 1 (foreground_unavailable)
  - Failed total 1404269 / 2045454
  - Failed cpu 319073.5 / 694729
  - Through first observation, including later failures (24) 325430 / 900856
- mako verified 23/24
  - 1 at launch, step 0 (no accessible window)
  - Failed total 4111833 / 4111833
  - Failed cpu 116197 / 116197
  - Through first observation, including later failures (23) 212537 / 369715
- client verified 24/24
  - Through first observation, including later failures (24) 151857.5 / 423113

Verified sessions only.

| Metric | CUA | Stock | Client |
|---|---:|---:|---:|
| Setup through launch | — | 117641 / 228709 | 139316.5 / 385562 |
| Setup CPU | — | 76309 / 154072 | 76630.5 / 265077 |
| First observe | — | 92695 / 97807 | 10509 / 25901 |
| First trees (#) | — | 1 / 1 | 1 / 1 |
| First observe calls (#) | — | 2 / 2 | 1 / 1 |
| Through first observe | — | 212537 / 369715 | 151857.5 / 423113 |
| Route | — | 435535 / 759013 | 165898.5 / 339935 |
| Route driver CPU | — | 60000 / 190000 | 60000 / 110000 |
| Priority | — | 425767 / 785105 | 167814 / 461865 |
| Reopen | — | 152983 / 363740 | 132415.5 / 315254 |
| Total | — | 1167882 / 2284657 | 647465 / 1549114 |
| CPU | — | 515654 / 1498439 | 494785 / 1130032 |
| Trees (#) | — | 6 / 6 | 6 / 6 |
| Waits (#) | — | 6 / 6 | 0 / 0 |
| Driver calls (#) | — | 25 / 25 | 19 / 19 |
| Policy startup | — | 7076 / 8221 | 7179 / 16374 |
| Driver startup | — | 228 / 319 | 228.5 / 1071 |
| Editor launch | — | 110361 / 220450 | 122717 / 369036 |
| Driver RSS (KiB) | — | 6228 / 6244 | 6226 / 6244 |
| Driver CPU | — | 140000 / 400000 | 120000 / 270000 |
| Tree (bytes) | — | 9128 / 9128 | 9128 / 9128 |
| Prompt (bytes) | — | 249 / 249 | 249 / 249 |
| Tool pipe (bytes) | — | 11734 / 11734 | 11350 / 11350 |
| Fifth observe | — | 93727 / 135456 | 10927 / 32204 |
| Fifth action | — | 47844 / 75005 | 43534 / 87983 |
| bind | — | 10039 / 32785 | 10160 / 21175 |
| observe | — | 565390 / 671311 | 66715 / 118984 |
| encode | — | 434 / 1821 | 364 / 843 |
| infer | — | 292 / 836 | 266.5 / 539 |
| ipc | — | 247 / 898 | 201.5 / 397 |
| action | — | 165934 / 457575 | 141064 / 311657 |
| verify | — | 116567 / 374729 | 111105 / 277399 |

- cua / client withheld (no verified pairs)
- mako / client first_done (23 matched pairs) 1.5219 / 1.7227 ×
- mako / client total (23 matched pairs) 1.7623 / 2.2564 ×
- mako / client cpu (23 matched pairs) 1.0847 / 1.3961 ×

## pluma

- cua verified 24/24
  - Through first observation, including later failures (24) 312056.5 / 592996
- mako verified 12/24
  - 1 at action, step 4 (RUN stale)
  - 10 at action, step 5 (RUN stale)
  - 1 at observe, step 1 (RuntimeError)
  - Failed total 2136171 / 2460822
  - Failed cpu 870351.5 / 1668468
  - Through first observation, including later failures (23) 1025225 / 1093303
- client verified 24/24
  - Through first observation, including later failures (24) 729350.5 / 919989

Verified sessions only.

| Metric | CUA | Stock | Client |
|---|---:|---:|---:|
| Setup through launch | 236521 / 495110 | 176474.5 / 181822 | 177139.5 / 476306 |
| Setup CPU | 166133 / 422042 | 151875 / 161912 | 154108.5 / 448145 |
| First observe | 72407 / 97731 | 851026.5 / 890285 | 549118 / 566160 |
| First trees (#) | 1 / 1 | 5 / 5 | 2 / 2 |
| First observe calls (#) | 1 / 1 | 24 / 25 | 93.5 / 120 |
| Through first observe | 312056.5 / 592996 | 1028452 / 1066219 | 729350.5 / 919989 |
| Route | 446342 / 719364 | 1357990 / 1508757 | 708297.5 / 800078 |
| Route driver CPU | 105000 / 250000 | 280000 / 390000 | 50000 / 120000 |
| Priority | 497796.5 / 948121 | 1240546 / 1696305 | 750800.5 / 1062711 |
| Reopen | 149897 / 317938 | 153614.5 / 344647 | 162184 / 305096 |
| Total | 1360130.5 / 2594772 | 2929546 / 3755825 | 1810800.5 / 2585167 |
| CPU | 864768.5 / 1869036 | 1249144.5 / 2291795 | 677332.5 / 1568831 |
| Trees (#) | 6 / 6 | 14 / 14 | 8 / 8 |
| Waits (#) | 0 / 0 | 36.5 / 39 | 100 / 129 |
| Driver calls (#) | 13 / 13 | 63.5 / 66 | 121 / 150 |
| Policy startup | 7087 / 11881 | 7020.5 / 7583 | 7100 / 8290 |
| Driver startup | 61061.5 / 115137 | 199.5 / 380 | 222.5 / 282 |
| Editor launch | 167695.5 / 367471 | 168974 / 174089 | 169491.5 / 468606 |
| Driver RSS (KiB) | 79892 / 85172 | 6302 / 6328 | 7860 / 7952 |
| Driver CPU | 215000 / 580000 | 610000 / 1150000 | 100000 / 230000 |
| Tree (bytes) | 50924 / 50924 | 8020 / 8020 | 8020 / 8020 |
| Prompt (bytes) | 249 / 249 | 249 / 249 | 249 / 249 |
| Tool pipe (bytes) | 565267 / 567433 | 16353 / 17172 | 16690 / 18546 |
| Fifth observe | 154379 / 294370 | 765561 / 805024 | 10749.5 / 20827 |
| Fifth action | 3736.5 / 6951 | 115870 / 387699 | 39750.5 / 75095 |
| bind | 1581.5 / 2584 | 9954.5 / 14416 | 10019 / 24429 |
| observe | 817810 / 1582214 | 2074852 / 2127960 | 1200820.5 / 1233394 |
| encode | 743 / 1096 | 529 / 1110 | 387 / 795 |
| infer | 235 / 286 | 368 / 477 | 286.5 / 570 |
| ipc | 200.5 / 268 | 284.5 / 588 | 240 / 667 |
| action | 29689 / 63548 | 420600 / 904773 | 168404.5 / 505740 |
| verify | 107659.5 / 218392 | 75414.5 / 155617 | 73743.5 / 263879 |

- cua / client first_done (24 matched pairs) 0.4283 / 0.7002 ×
- cua / client total (24 matched pairs) 0.7515 / 1.0044 ×
- cua / client cpu (24 matched pairs) 1.26725 / 1.3668 ×
- mako / client first_done (12 matched pairs) 1.4206 / 1.542 ×
- mako / client total (12 matched pairs) 1.6122 / 1.6913 ×
- mako / client cpu (12 matched pairs) 1.8621 / 2.0428 ×
