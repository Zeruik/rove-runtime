// Derived by tools/report.py from evidence/trials.jsonl
const trialMedians = [
  {
    "platform": "Windows",
    "mode": "local",
    "us": [
      0.1,
      0.2,
      0.2
    ],
    "throughput": 5384287,
    "cpu": 100.9,
    "mib": 19.41,
    "p99_range": [
      0.1,
      0.2
    ],
    "confirmed": 10000000
  },
  {
    "platform": "Windows",
    "mode": "local_rvf",
    "us": [
      0.3,
      0.4,
      0.5
    ],
    "throughput": 2319004,
    "cpu": 92.1,
    "mib": 19.42,
    "p99_range": [
      0.4,
      0.6
    ],
    "confirmed": 10000000
  },
  {
    "platform": "Windows",
    "mode": "pipe_codec",
    "us": [
      28.2,
      59.7,
      96.3
    ],
    "throughput": 30681,
    "cpu": 83.1,
    "mib": 23.1,
    "p99_range": [
      85.7,
      470.9
    ],
    "confirmed": 150000
  },
  {
    "platform": "Windows",
    "mode": "pipe_graph",
    "us": [
      34.8,
      68.6,
      105.3
    ],
    "throughput": 26593,
    "cpu": 84.2,
    "mib": 23.07,
    "p99_range": [
      82.3,
      138.3
    ],
    "confirmed": 150000
  },
  {
    "platform": "Linux WSL 2",
    "mode": "local",
    "us": [
      0.085,
      0.11,
      0.14
    ],
    "throughput": 3404676,
    "cpu": 100.0,
    "mib": 18.71,
    "p99_range": [
      0.064,
      0.143
    ],
    "confirmed": 10000000
  },
  {
    "platform": "Linux WSL 2",
    "mode": "local_rvf",
    "us": [
      0.371,
      0.459,
      0.575
    ],
    "throughput": 1143188,
    "cpu": 100.0,
    "mib": 18.75,
    "p99_range": [
      0.262,
      0.579
    ],
    "confirmed": 10000000
  },
  {
    "platform": "Linux WSL 2",
    "mode": "pipe_codec",
    "us": [
      80.612,
      167.972,
      729.393
    ],
    "throughput": 7669,
    "cpu": 92.4,
    "mib": 19.44,
    "p99_range": [
      105.779,
      1050.218
    ],
    "confirmed": 150000
  },
  {
    "platform": "Linux WSL 2",
    "mode": "pipe_graph",
    "us": [
      56.877,
      137.49,
      209.8
    ],
    "throughput": 13792,
    "cpu": 87.6,
    "mib": 19.43,
    "p99_range": [
      100.635,
      2263.771
    ],
    "confirmed": 150000
  }
];
