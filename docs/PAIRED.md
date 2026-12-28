# Same-message comparison / 同消息对照

**Limited intra-process experiment.** [Run 52117478486](https://github.com/Zeruik/rove-runtime/actions/runs/52117478486/job/161154364711) · [revision e79df39](https://github.com/Zeruik/rove-runtime/tree/e79df39aa5e634b4655f61eae680a5d893154a7f) · [12 observed trial rows](../evidence/paired-short.jsonl) · [method](BENCHMARK.md). This source revision follows the frozen alpha.1 tag.

One Ubuntu 24.04 hosted VM reported AMD EPYC 7763. Both modes used the same pinned logical processor in a network-isolated Jazzy container, the same generated sensor_msgs/msg/Temperature object (56 bytes in this build), a C++17 program compiled with GCC, a single application process, two nodes, one sample in flight, depth one, best effort and volatile delivery. The message includes a fixed lab_probe frame, a synthetic stamp and two doubles. A common receiver validates every payload and every sequence. Both inputs use the const-reference publishing API. Rove uses shared ownership, and Jazzy enables intra-process communication and its SingleThreadedExecutor. No other subscriptions were present on this topic.

|Path|p50 ns|p95 ns|p99 ns|p99 range ns|msg/s|CPU % of one core|Peak MiB|Verified / missing / duplicated|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|Rove typed queue + next|60|61|61|61–70|10,055,720|100.00|20.21|3,000,000 / 0 / 0|
|Jazzy rclcpp + spin_once|2,013.5|2,079|2,139|2,123–2,153|465,665|100.00|30.21|3,000,000 / 0 / 0|

Medians of six trials per path, alternating order. Each trial warmed up with 20,000 deliveries and measured 500,000. Source-to-consumer latency ends at callback entry. Validation, return and loop work are included in throughput. Peak RSS includes linked libraries and a 4 MB vector. CPU rounds to one busy core for both modes. The executable links rclcpp in both cases, but only its Jazzy mode initializes ROS. The Rove path does not load an equivalent discovery, timer or executor service. The generated message type is a test-only dependency. These data cannot rank DDS implementations, compare durable or reliable delivery, establish behavior under contention or predict overall robotics performance.

**Important limitation.** The median measured intervals were approximately 49.7 ms for the Rove path and 1,073.7 ms for the Jazzy path. The faster loop is especially sensitive to virtual scheduling and timer granularity. This initial experiment motivated a second, longer series. Keep the series separate. The exact pinned client version was ros-jazzy-rclcpp 28.1.24-1noble.20261212.152154 in the [Jazzy environment](ROS2.md).

本次比较限定为同一台虚拟机、同一个 CPU 逻辑核、同一生成类型的进程内闭环投递。两端都使用常量引用发布，在同一个接收函数入口计时，校验每条内容和顺序。Rove 的显式轮转读取路径在这组条件下延迟较低，吞吐较高。ROS 2 的执行器还承担更广的调度职责，结果不能外推到跨进程、网络、高并发、整套生态或可靠交付。两端 CPU 均约占满一个核心。该版本没有把 ROS 依赖引入 Rove 产品。
