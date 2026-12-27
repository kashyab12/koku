# Scripted local decisions on Linux ARM64

16/24 planned sessions fully verified. Every cell shows median / nearest-rank p95 in µs unless marked.

Six sessions planned per arm and app. Task wall includes binding, three decisions, three actions and independent verification. Session total adds startup, launch, reopen and cleanup. Ratios divide paired CUA time by Mako time before aggregation.

## featherpad

- cua verified 0/6, 6 action (foreground_unavailable)
- mako verified 4/6, 2 launch (no accessible window)

Ratios withheld. Timing distributions below cover verified sessions only.

| Failed arm | Session µs | Driver CPU µs per attempted task | Driver RSS KiB |
|---|---:|---:|---:|
| cua | 1737752.5 / 2609839 | 130000 / 190000 | 73404 / 74000 |
| mako | 4096866 / 4097642 | — | — |

| Interval | CUA | Mako | CUA / Mako |
|---|---:|---:|---:|
| model_start | — | 10071 / 13233 | — |
| startup | — | 425.5 / 2283 | — |
| launch | — | 163668 / 267290 | — |
| route | — | 581183.5 / 817066 | — |
| priority | — | 632459 / 914642 | — |
| reopen | — | 214711.5 / 369417 | — |
| total | — | 1917579.5 / 2416941 | — |

### featherpad · route

| Stage or cost | CUA | Mako |
|---|---:|---:|
| bind | — | 3719.5 / 5476 |
| observe | — | 98359.5 / 126915 |
| encode | — | 89 / 198 |
| infer | — | 82 / 260 |
| ipc | — | 60 / 687 |
| action | — | 25227 / 103325 |
| verify | — | 50205.5 / 153520 |
| reads | — | 1 / 1 |
| tree_bytes | — | 1521 / 1522 |
| prompt_bytes | — | 39 / 40 |
| runner_cpu | — | 28631.5 / 44890 |
| model_cpu | — | 0 / 0 |
| driver_cpu | — | 80000 / 110000 |
| app_cpu | — | 125000 / 160000 |
| driver_rss_kib | — | 6204 / 6220 |
| model_rss_kib | — | 9024 / 9040 |
| app_rss_kib | — | 91336 / 91360 |

### featherpad · priority

| Stage or cost | CUA | Mako |
|---|---:|---:|
| bind | — | 2889 / 6514 |
| observe | — | 98458.5 / 143015 |
| encode | — | 94.5 / 244 |
| infer | — | 45.5 / 175 |
| ipc | — | 57 / 173 |
| action | — | 38112.5 / 140981 |
| verify | — | 52775.5 / 170957 |
| reads | — | 1 / 1 |
| tree_bytes | — | 1523 / 1524 |
| prompt_bytes | — | 44 / 45 |
| runner_cpu | — | 28254.5 / 42363 |
| model_cpu | — | 0 / 0 |
| driver_cpu | — | 90000 / 130000 |
| app_cpu | — | 130000 / 180000 |
| driver_rss_kib | — | 6214 / 6228 |
| model_rss_kib | — | 9024 / 9040 |
| app_rss_kib | — | 91368 / 91380 |

## pluma

- cua verified 6/6
- mako verified 6/6

| Interval | CUA | Mako | CUA / Mako |
|---|---:|---:|---:|
| model_start | 8973 / 19296 | 8769 / 18218 | — |
| startup | 119242.5 / 220424 | 440 / 2592 | — |
| launch | 250216.5 / 346097 | 220987.5 / 270352 | — |
| route | 594080.5 / 726402 | 1465729.5 / 1532152 | 0.408 / 0.572 |
| priority | 993182.5 / 1381888 | 895316.5 / 976870 | 1.127 / 1.604 |
| reopen | 168148.5 / 205057 | 173592 / 226694 | — |
| total | 2183854.5 / 2543816 | 2739398.5 / 2989963 | 0.818 / 0.928 |

### pluma · route

| Stage or cost | CUA | Mako |
|---|---:|---:|
| bind | 0 / 13406 | 2869.5 / 12300 |
| observe | 170466 / 289339 | 132057.5 / 874392 |
| encode | 110.5 / 517 | 102.5 / 488 |
| infer | 42.5 / 1043 | 54.5 / 449 |
| ipc | 71 / 893 | 67.5 / 2001 |
| action | 10737.5 / 20527 | 100643.5 / 197013 |
| verify | 18409.5 / 61326 | 14394.5 / 26565 |
| reads | 1 / 1 | 1 / 5 |
| tree_bytes | 8465 / 8483 | 1320 / 1321 |
| prompt_bytes | 39 / 40 | 39 / 40 |
| runner_cpu | 23140.5 / 26289 | 22745.5 / 25511 |
| model_cpu | 0 / 10000 | 0 / 0 |
| driver_cpu | 155000 / 190000 | 325000 / 370000 |
| app_cpu | 160000 / 190000 | 180000 / 250000 |
| driver_rss_kib | 78468 / 78632 | 6278 / 6300 |
| model_rss_kib | 9010 / 9048 | 9022 / 9044 |
| app_rss_kib | 103834 / 103900 | 103700 / 103748 |

### pluma · priority

| Stage or cost | CUA | Mako |
|---|---:|---:|
| bind | 0 / 0 | 2924.5 / 10679 |
| observe | 231746 / 537865 | 127215.5 / 377874 |
| encode | 101.5 / 414 | 100 / 320 |
| infer | 32.5 / 116 | 50 / 239 |
| ipc | 46 / 151 | 60 / 2228 |
| action | 7998 / 14061 | 71990.5 / 282914 |
| verify | 16846.5 / 89186 | 14834 / 22765 |
| reads | 1 / 1 | 1 / 3 |
| tree_bytes | 8505 / 8509 | 1354 / 1355 |
| prompt_bytes | 44 / 45 | 44 / 45 |
| runner_cpu | 25525.5 / 66023 | 20411 / 26207 |
| model_cpu | 0 / 0 | 0 / 0 |
| driver_cpu | 195000 / 220000 | 330000 / 370000 |
| app_cpu | 170000 / 230000 | 130000 / 240000 |
| driver_rss_kib | 82744 / 83136 | 6308 / 6316 |
| model_rss_kib | 9010 / 9048 | 9022 / 9044 |
| app_rss_kib | 103854 / 103932 | 103732 / 103780 |
