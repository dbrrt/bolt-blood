# Benchmark method

`bench/run.py` builds bolt-blood from this checkout and [Bolt](https://github.com/dbrrt/bolt) from tag `v0.0.4`, then measures both. It needs Blood, Zig 0.16.0, Python 3, a C compiler, and git.

```bash
bench/run.py                        # 7 rounds, about 6 minutes
bench/run.py --also ../bolt         # measure another Bolt checkout too
```

## What runs

- Bolt is built with `-Doptimize=ReleaseFast`, bolt-blood with `--release` and `BLOOD_CPU=native`. Both use one worker per CPU.
- Every round starts each server afresh. The order is reversed every other round.
- `keepalive` and `pipeline` come from Bolt's own `bolt-bench`: 64 connections, 1 s of warm-up, 3 s measured, 1 or 8 requests in flight on each connection.
- `deep` comes from [`deep.c`](deep.c): 4 connections, 128 requests in each batch, 3 s, no warm-up. `minimal` sends only `Host`. `browser` sends seven headers.
- CPU is the server's user and system time divided by the requests answered.

## How to read it

- Client and server share one machine. In `keepalive` and `pipeline` nearly all server time is in the kernel, so those rows say little about either library.
- Both servers answer `minimal` requests from a shortcut that skips the general parser. `deep-browser` does not take it, so it is the row that compares the parsers.
- `deep` stops at 128 because Bolt `v0.0.4` stalls or closes the connection at 192 and above.
- bolt-blood has HTTP/1.1 only. Bolt also has HTTP/2, HTTP/3, TLS, gRPC, and WebSocket.

## Results

Apple M4 Pro, 12 CPUs, macOS 26.6.2, Blood v0.0.28, Zig 0.16.0. 7 rounds. Other programs were running, with a load average of 9.4 at the end.

| Workload | Target | median req/s | min | max | p50 ms | p99 ms | CPU ns/req | errors |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| plaintext-keepalive | bolt-blood | 192,425 | 188,389 | 195,890 | 0.32 | 0.40 |  | 0 |
| plaintext-keepalive | bolt v0.0.4 | 194,190 | 183,040 | 196,515 | 0.32 | 0.39 |  | 0 |
| document-keepalive | bolt-blood | 194,072 | 186,400 | 196,500 | 0.32 | 0.39 |  | 0 |
| document-keepalive | bolt v0.0.4 | 194,401 | 191,156 | 197,003 | 0.32 | 0.39 |  | 0 |
| plaintext-pipeline | bolt-blood | 1,537,557 | 1,312,285 | 1,552,987 | 0.32 | 0.42 |  | 0 |
| plaintext-pipeline | bolt v0.0.4 | 1,534,501 | 1,475,448 | 1,567,013 | 0.33 | 0.40 |  | 0 |
| document-pipeline | bolt-blood | 1,542,379 | 1,523,243 | 1,564,456 | 0.32 | 0.40 |  | 0 |
| document-pipeline | bolt v0.0.4 | 1,533,733 | 1,499,517 | 1,583,568 | 0.33 | 0.40 |  | 0 |
| deep-minimal | bolt-blood | 20,145,877 | 18,453,376 | 21,408,768 |  |  | 44 | 0 |
| deep-minimal | bolt v0.0.4 | 19,913,941 | 18,331,264 | 21,415,808 |  |  | 44 | 0 |
| deep-browser | bolt-blood | 1,920,555 | 1,806,507 | 1,941,675 |  |  | 517 | 0 |
| deep-browser | bolt v0.0.4 | 2,220,288 | 1,925,803 | 2,262,699 |  |  | 446 | 0 |
