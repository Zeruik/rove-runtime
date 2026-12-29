# ROE1 · Shared historical observations / 共享主题历史观测

## Scope fixed before execution

Two independent trusted local replay publishers read the same frozen indoor archive. Each issues the same six temperatures and three humidity observations. One receiver. Use one shared standard topic per kind and one shared envelope topic for both kinds. Compare the plain RN1 body and ROE1 locally, then standard Temperature / RelativeHumidity and ROE1 in a UInt8MultiArray carrier on the three existing isolated images. Two outstanding replay admissions per round, one per publisher. Keep RNX1 and RNX2 separate.

Never pair a standard callback to an envelope. Bare standard message fields alone cannot select either replay publisher. The result is unknown even after another callback resolves. No use of callback order, graph identity, transport metadata or Header.seq. The envelope carries a declared source, recording and replay identity inside one message. It is trusted lab metadata only. No identity guarantee across untrusted senders.

Cancel A's second humidity admission while unresolved, reconnect only A for the subsequent rows, reject late old-generation evidence and duplicate admissions without retransmission. Keep raw archive bytes and local outcomes unchanged. Compare received message counts, serialization bytes and temporary length-prefixed storage plus original files. Do not infer network bytes, timing superiority or real-time availability. No new SDK, device, command interface or prediction.
