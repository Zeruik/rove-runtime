# Queue measurements / 队列测量

Eight trials per combination, each with 65,536 warm-up and 4,194,304 measured publications. Constant bursts of 16, depth 16. Median percentiles in ns. Rates in millions per second. The separate allocation probe counts scalar new calls and requested bytes over 4,096 publications. The timing histogram consumes memory and has an overflow counter. [All rows](../evidence/queues.jsonl) can be checked with python tools/queue_bench.py --check evidence/queues.jsonl.

|OS|Readers|Storage|Read|p50|p95|p99|Pub/s M|Delivery/s M|CPU %|Peak MiB|Calls|Bytes|
|---|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|windows|1|shared|next|900|1000|1250|9.228|9.228|99.7|8.07|4096|196608|
|windows|1|shared|batch16|900|1100|1100|9.030|9.030|98.9|8.08|4096|196608|
|windows|4|shared|next|1900|2500|2700|4.065|16.262|99.9|8.08|4096|196608|
|windows|4|shared|batch16|2100|2800|3000|3.846|15.383|99.4|8.08|4096|196608|
|windows|1|inline|next|600|650|700|13.821|13.821|97.2|8.08|0|0|
|windows|1|inline|batch16|700|700|800|13.329|13.329|100.0|8.08|0|0|
|windows|4|inline|next|1500|2200|2400|5.326|21.305|99.7|8.08|0|0|
|windows|4|inline|batch16|1700|2500|2650|4.878|19.513|99.1|8.08|0|0|
|wsl2|1|shared|next|604.5|712.5|894|12.906|12.906|100.0|7.46|4096|196608|
|wsl2|1|shared|batch16|666|743.5|927.5|12.890|12.890|100.0|7.47|4096|196608|
|wsl2|4|shared|next|1457.5|2031|2586.5|5.344|21.377|100.0|7.47|4096|196608|
|wsl2|4|shared|batch16|1553.5|2111|2529|5.333|21.332|100.0|7.46|4096|196608|
|wsl2|1|inline|next|550|686|766|13.807|13.807|100.0|7.47|0|0|
|wsl2|1|inline|batch16|690.5|822|920.5|13.102|13.102|100.0|7.47|0|0|
|wsl2|4|inline|next|1478.5|2167|2529.5|5.291|21.164|100.0|7.47|0|0|
|wsl2|4|inline|batch16|1718|2334|2504.5|5.091|20.364|100.0|7.47|0|0|

Inline snapshots remove per-message allocation in this probe but consume more space per reader slot. Batch retrieval has no universal speed advantage. Keep shared immutable ownership as the default. The Ubuntu WSL 2 four-reader inline batch path lost throughput compared with single-step reading.

内联小消息消除了这组探针统计到的逐条分配，但读端槽位更大。四读端下批量读取可能反而降低吞吐，默认继续共享不可变消息。
