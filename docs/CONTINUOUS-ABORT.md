# N4 · Early wakeup / 提前唤醒

[First Windows attempt](../evidence/continuous-win-abort.jsonl) stopped at floor. Callback 7 completed at +7.2922 ms and 11 at +7.6215 ms, both before the required +8 ms boundary. A single sleep_until returned too soon. No temperature was exposed in those empty decisions. First healthy-reader deadline misses for ordinary, hold and velocity were respectively 5, 10 and 8. Ordinary missed the step. These negative results stand. The original probe did not capture generation or dispatch timestamps, so none of its arms can certify the input timing requirement.

Before another trial, retain all four rows, recheck the steady clock after each sleep, record generation and dispatch times and validate both in all six modes. One complete pass per OS with identical corrected instrumentation. Retain every late decision. No change to targets, input, order, budget, priority, system timer or scoring. No Linux timing trial started before this correction.

保留首次中止前的四组数据。两次空值回调早于规定可见时间。统一补记生成与派发时间，并在唤醒后校验时钟。原有超时不作废，后续结果与首批分列。
