// Derived by tools/report.py from evidence/trials.jsonl
const trialMedians = [
  {
    "platform": "Windows",
    "mode": "local",
    "us": [
      0.1,
      0.1,
      0.2
    ],
    "throughput": 8843547,
    "cpu": 94.5,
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
      0.2,
      0.3,
      0.3
    ],
    "throughput": 3781308,
    "cpu": 97.5,
    "mib": 19.43,
    "p99_range": [
      0.3,
      0.4
    ],
    "confirmed": 10000000
  },
  {
    "platform": "Windows",
    "mode": "pipe_codec",
    "us": [
      16.5,
      36.6,
      59.5
    ],
    "throughput": 48273,
    "cpu": 84.4,
    "mib": 23.0,
    "p99_range": [
      55.8,
      82.5
    ],
    "confirmed": 150000
  },
  {
    "platform": "Windows",
    "mode": "pipe_graph",
    "us": [
      18.7,
      46.1,
      72.7
    ],
    "throughput": 41337,
    "cpu": 87.3,
    "mib": 23.04,
    "p99_range": [
      62.3,
      75.1
    ],
    "confirmed": 150000
  },
  {
    "platform": "Linux WSL 2",
    "mode": "local",
    "us": [
      0.038,
      0.04,
      0.04
    ],
    "throughput": 15100527,
    "cpu": 100.0,
    "mib": 18.72,
    "p99_range": [
      0.04,
      0.054
    ],
    "confirmed": 10000000
  },
  {
    "platform": "Linux WSL 2",
    "mode": "local_rvf",
    "us": [
      0.187,
      0.19,
      0.192
    ],
    "throughput": 4598739,
    "cpu": 100.0,
    "mib": 18.72,
    "p99_range": [
      0.192,
      0.201
    ],
    "confirmed": 10000000
  },
  {
    "platform": "Linux WSL 2",
    "mode": "pipe_codec",
    "us": [
      31.928,
      48.419,
      72.243
    ],
    "throughput": 28529,
    "cpu": 84.6,
    "mib": 19.42,
    "p99_range": [
      63.561,
      74.674
    ],
    "confirmed": 150000
  },
  {
    "platform": "Linux WSL 2",
    "mode": "pipe_graph",
    "us": [
      32.184,
      47.373,
      70.146
    ],
    "throughput": 28218,
    "cpu": 84.8,
    "mib": 19.46,
    "p99_range": [
      68.412,
      79.315
    ],
    "confirmed": 150000
  }
];
