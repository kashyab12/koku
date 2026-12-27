## script pilot

cua 6/6 verified.
client 6/6 verified.

Metric | CUA p50 | CUA p95 | Mako p50 | Mako p95
---|---:|---:|---:|---:
bind ms | 1.518 | 1.749 | 11.168 | 12.102
observe ms | 970.957 | 1077.204 | 1166.083 | 1185.235
encode ms | 0.791 | 0.826 | 0.326 | 0.437
plan ms | 0.278 | 0.434 | 0.307 | 0.33
tokenize ms | 0.642 | 1.025 | 0.622 | 0.695
ipc ms | 0.405 | 2.901 | 0.361 | 0.373
fresh ms | 79.29 | 84.197 | 71.064 | 78.801
action ms | 30.589 | 41.645 | 170.167 | 198.578
verify ms | 97.805 | 350.914 | 73.433 | 80.62
total ms | 1623.737 | 4150.035 | 1874.157 | 1916.867
to_launch ms | 274.044 | 2492.364 | 215.717 | 222.358
model_start ms | 45.615 | 77.605 | 44.327 | 49.199
startup ms | 59.442 | 2231.931 | 1.386 | 2.104
launch ms | 168.378 | 182.318 | 169.726 | 174.153
reopen ms | 148.854 | 165.179 | 153.94 | 165.209
cpu ms | 1006.911 | 1099.747 | 762.429 | 775.764
coalesce ms | 0.0 | 0.0 | 1085.25 | 1102.083
driver task CPU ms | 220.0 | 250.0 | 90.0 | 100.0
runner task CPU ms | 79.33 | 85.943 | 70.372 | 76.03
model task CPU ms | 0.0 | 0.0 | 0.0 | 0.0
app task CPU ms | 290.0 | 300.0 | 230.0 | 250.0
read retry time ms | 0.0 | 0.0 | 20.562 | 21.156
floor ms | 541.636 | 851.736 | 516.802 | 539.588
peak_KiB | 102792 | 103184 | 103064 | 103308
driver_max_KiB | 65660 | 67904 | 7784 | 7916
app_KiB | 103744 | 104068 | 103868 | 104040
policy_KiB | 41468 | 41592 | 41488 | 41544
pipe_bytes | 565149 | 567445 | 17842 | 20018
prompt_tokens | 91 | 91 | 91 | 91
key_tokens | 10 | 10 | 10 | 10
read_retries | 0 | 0 | 2 | 2

Mean CUA/Mako wall ratio 1.113×.

## shadow pilot

cua 6/6 verified.
60 tokens generated. 0 exact matches of 36
client 6/6 verified.
60 tokens generated. 0 exact matches of 36

Metric | CUA p50 | CUA p95 | Mako p50 | Mako p95
---|---:|---:|---:|---:
bind ms | 1.543 | 2.891 | 10.815 | 12.424
observe ms | 1034.108 | 1132.505 | 1167.606 | 1179.545
encode ms | 0.74 | 0.797 | 0.368 | 0.381
plan ms | 0.358 | 0.382 | 0.419 | 0.431
tokenize ms | 0.662 | 0.751 | 0.673 | 0.722
ipc ms | 0.61 | 1.167 | 0.622 | 0.738
fresh ms | 77.518 | 83.462 | 73.836 | 85.867
action ms | 32.465 | 43.268 | 169.099 | 184.512
verify ms | 100.02 | 137.712 | 75.706 | 80.188
total ms | 3692.867 | 4550.249 | 3896.064 | 3974.529
to_launch ms | 1429.162 | 1876.596 | 1417.313 | 1494.028
model_start ms | 1201.801 | 1574.85 | 1256.077 | 1319.11
startup ms | 60.022 | 109.639 | 1.311 | 1.569
launch ms | 164.405 | 191.742 | 169.551 | 181.836
reopen ms | 146.202 | 155.107 | 156.99 | 162.098
cpu ms | 2987.2 | 3920.744 | 2756.307 | 2835.202
coalesce ms | 0.0 | 0.0 | 1088.969 | 1099.711
driver task CPU ms | 250.0 | 300.0 | 90.0 | 100.0
runner task CPU ms | 78.749 | 80.709 | 71.092 | 80.293
model task CPU ms | 800.0 | 1370.0 | 790.0 | 810.0
app task CPU ms | 280.0 | 310.0 | 220.0 | 240.0
read retry time ms | 0.0 | 0.0 | 19.344 | 20.812
floor ms | 2521.187 | 3446.186 | 2514.48 | 2591.092
inference ms | 797.277 | 1362.549 | 789.855 | 811.81
peak_KiB | 1005516 | 1005680 | 1005368 | 1005724
driver_max_KiB | 66728 | 71344 | 7804 | 7944
app_KiB | 103864 | 103932 | 103872 | 104004
policy_KiB | 1005516 | 1005680 | 1005368 | 1005724
pipe_bytes | 565699 | 566805 | 16818 | 17650
prompt_tokens | 91 | 91 | 91 | 91
key_tokens | 10 | 10 | 10 | 10
read_retries | 0 | 0 | 2 | 2

Mean CUA/Mako wall ratio 0.987×.
