# PPC-2 preregistration / 预注册

Freeze before execution on 9ea3cf8. Publish every cell including ties, regressions and no coverage. No tuning. Use existing Dashboard v1 defaults with observations, persistence, velocity and guarded. Keep the observation-only default. Reject promotion if velocity raises all-decision MAE in any cell or any safety check fails.

Each mode and seed starts a new process. Seeds 11, 37, 83 rotate mode order left by 0, 1, 2. Windows and Linux independently compile and run. Cross each waveform with each transport condition. Reset state each cell. For i = 1..8192 deliver sample i unless lost and decide at capture(i+1). Reference truth i+1 stays outside the subscriber even for lost samples. Score all 8192 decisions including first and last, using latest received observation on every abstention. Also score observation MAE on each mode’s exact hint subset. Coverage = hints displayed / 8192. Compare all modes on identical full horizons. Missing truth in field data would be unscored with missing counts disclosed separately.

Let k = i + seed. Temperature in °C, variance 0.01. Integer division floors.

- smooth = 20 + 2 sin(2π k / 64)
- step = 20 + 3 ((k div 31) mod 2)
- noise = 20 + (high byte − 128) / 128. Start state = seed. Advance state = (1664525 × state + 1013904223) mod 2³² once per sample starting at i=1. Use its high byte in the same formula.

- clean = capture i × 100 ms
- drift = capture i × 100.01 ms (+100 ppm relative to the configured interval)
- loss = clean clock. Drop i mod 29 in {8,9,10}. Schedule hint delivery at expiry when i mod 7 = 0, otherwise at target. For expiry use a separate negative probe after viewing target without a delivered hint. Do not let this probe advance the main timeline. In every condition observation visibility lags capture by 5 ms.

Check every observation, opt-out, expiry, cancel and reset. No device or ROS path. Record individual phase and total steady-clock p50/p95/p99, throughput, process CPU and peak memory across nine cells per process. Retain raw results and report medians over seeds. CPU and throughput include scoring. Timers include instrumentation. No network latency claims.
