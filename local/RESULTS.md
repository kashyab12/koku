| Platform/task | Mako OK | CUA OK | Pairs OK | Mako ms p50/p95 | CUA ms p50/p95 | Paired median by run | Target |
|---|---:|---:|---:|---:|---:|---|---|
| macos ledger | 60/60 | 60/60 | 60 | 9.430 / 88.421 | 25.222 / 123.790 | 47=2.69×, 193=2.86× | below 10× |
| macos marker | 60/60 | 60/60 | 60 | 1.613 / 20.565 | 7.845 / 58.760 | 47=5.79×, 193=5.11× | below 10× |
| macos unicode | 60/60 | 60/60 | 60 | 2.486 / 23.888 | 8.388 / 41.489 | 47=4.82×, 193=5.01× | below 10× |
| wayland capture | 0/120 | 0/120 | 0 | — | — | — | unsupported |
| wayland edit | 120/120 | 120/120 | 120 | 6.813 / 18.661 | 40.274 / 66.450 | 1=5.34×, 2=5.85×, 3=6.26× | below 10× |
| wayland press | 120/120 | 120/120 | 120 | 8.846 / 29.414 | 94.733 / 132.242 | 1=10.46×, 2=11.28×, 3=11.06× | 10× |
| wayland read | 120/120 | 120/120 | 120 | 2.447 / 6.515 | 20.514 / 34.276 | 1=8.73×, 2=9.32×, 3=7.93× | below 10× |
| windows edit | 60/60 | 60/60 | 60 | 28.215 / 31.460 | 11.887 / 12.809 | 1=0.42×, 2=0.42×, 3=0.42× | below 10× |
| windows popup-edit | 0/20 | 20/20 | 0 | — | — | — | incomplete |
| windows popup-press | 0/20 | 20/20 | 0 | — | — | — | incomplete |
| windows popup-read | 20/20 | 20/20 | 20 | 7.245 / 8.210 | 7.677 / 8.661 | 4=1.07× | limited |
| windows press | 60/60 | 60/60 | 60 | 28.153 / 30.191 | 12.683 / 13.844 | 1=0.45×, 2=0.45×, 3=0.44× | below 10× |
| windows read | 60/60 | 60/60 | 60 | 9.398 / 10.473 | 10.710 / 12.446 | 1=1.15×, 2=1.14×, 3=1.17× | below 10× |
| x11 capture | 120/120 | 120/120 | 120 | 6.143 / 17.204 | 5.881 / 19.051 | 1=0.96×, 2=1.00×, 3=0.92× | below 10× |
| x11 edit | 120/120 | 120/120 | 120 | 5.647 / 27.372 | 11.072 / 56.191 | 1=1.65×, 2=1.73×, 3=2.26× | below 10× |
| x11 press | 108/120 | 120/120 | 108 | 5.459 / 23.605 | 17.904 / 38.629 | 1=2.81×, 2=2.83×, 3=3.35× | incomplete |
| x11 read | 120/120 | 120/120 | 120 | 1.698 / 8.584 | 4.789 / 22.233 | 1=2.78×, 2=3.13×, 3=2.70× | below 10× |

| Negative control | Expected Mako / CUA | Mako correct | CUA correct |
|---|---|---:|---:|
| wayland disabled | refused / refused | 3/3 | 3/3 |
| wayland stale | stale / stale | 3/3 | 3/3 |
| windows minimized | stale / refused | 12/12 | 12/12 |
| windows stale | stale / stale | 12/12 | 12/12 |
| x11 disabled | refused / refused | 3/3 | 3/3 |
| x11 stale | stale / stale | 3/3 | 3/3 |
