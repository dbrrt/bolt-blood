#!/usr/bin/env python3
"""Measures bolt-blood against Bolt. Builds both first."""
import argparse, os, re, socket, statistics, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "bench" / ".cache"
BOLT_REPO = "https://github.com/dbrrt/bolt.git"
BOLT_TAG = "v0.0.4"
PORT = 18090
CONNECTIONS = 64
DEEP_CONNECTIONS = 4
SECONDS = 3
WORKLOADS = ["plaintext-keepalive", "document-keepalive", "plaintext-pipeline", "document-pipeline",
             "deep-minimal", "deep-browser"]
LINE = re.compile(r"\S+\s+(\S+)\s+(\d+) req/s\s+p50\s+([\d.]+) ms\s+p99\s+([\d.]+) ms\s+errors (\d+)")


def build(also):
    CACHE.mkdir(exist_ok=True)
    checkout = CACHE / f"bolt-{BOLT_TAG}"
    if not checkout.exists():
        subprocess.run(["git", "-c", "advice.detachedHead=false", "clone", "-q", "--depth", "1",
                        "--branch", BOLT_TAG, BOLT_REPO, str(checkout)], check=True)
    subprocess.run(["zig", "build", "-Doptimize=ReleaseFast"], cwd=checkout, check=True)
    subprocess.run(["blood", "build", "bolt.main", "-o", "bin/bolt-blood", "--release"], cwd=ROOT,
                   env={**os.environ, "BLOOD_CPU": "native"}, check=True, stdout=subprocess.DEVNULL)
    subprocess.run(["cc", "-O2", "-pthread", "-o", str(CACHE / "deep"), str(ROOT / "bench/deep.c")], check=True)
    out = checkout / "zig-out" / "bin"
    targets = {"bolt-blood": ROOT / "bin/bolt-blood", f"bolt {BOLT_TAG}": out / "bolt"}
    if also:
        subprocess.run(["zig", "build", "-Doptimize=ReleaseFast"], cwd=also, check=True)
        targets[f"bolt at {also.name}"] = also / "zig-out" / "bin" / "bolt"
    return targets, out / "bolt-bench"


def start(binary):
    with socket.socket() as probe:
        if probe.connect_ex(("127.0.0.1", PORT)) == 0:
            sys.exit(f"port {PORT} is in use")
    server = subprocess.Popen([str(binary), "--port", str(PORT)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(100):
        time.sleep(0.05)
        with socket.socket() as probe:
            if probe.connect_ex(("127.0.0.1", PORT)) == 0:
                return server
    server.kill()
    sys.exit(f"{binary} did not start")


def cpu_seconds(pid):
    text = subprocess.check_output(["ps", "-o", "time=", "-p", str(pid)], text=True).strip()
    return sum(float(part) * 60 ** i for i, part in enumerate(reversed(text.replace("-", ":").split(":"))))


def measure(name, binary, loadgen, samples):
    server = start(binary)
    try:
        text = subprocess.check_output([str(loadgen), "--name", "target", "--port", str(PORT), "--connections",
                                        str(CONNECTIONS), "--warmup", "1", "--duration", str(SECONDS)], text=True)
        rows = LINE.findall(text)
        if [r[0] for r in rows] != WORKLOADS[:4]:
            sys.exit(f"unexpected bolt-bench output:\n{text}")
        for workload, rate, p50, p99, errors in rows:
            samples[name, workload].append((float(rate), float(p50), float(p99), int(errors), None))
        for kind in ["minimal", "browser"]:
            before = cpu_seconds(server.pid)
            count = int(subprocess.check_output([str(CACHE / "deep"), str(PORT), str(DEEP_CONNECTIONS),
                                                 str(SECONDS), kind], text=True))
            cpu = (cpu_seconds(server.pid) - before) / count * 1e9
            samples[name, "deep-" + kind].append((count / SECONDS, None, None, 0, cpu))
    finally:
        server.kill()
        server.wait()
    time.sleep(0.3)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rounds", type=int, default=7)
    parser.add_argument("--also", type=Path, help="another Bolt checkout to build and measure")
    args = parser.parse_args()
    rounds = args.rounds
    targets, loadgen = build(args.also)
    samples = {(t, w): [] for t in targets for w in WORKLOADS}
    for r in range(rounds):
        order = list(targets.items())
        if r % 2: order.reverse()
        for name, binary in order: measure(name, binary, loadgen, samples)
    print(f"{rounds} rounds, load average {os.getloadavg()[0]:.1f}\n")
    print("| Workload | Target | median req/s | min | max | p50 ms | p99 ms | CPU ns/req | errors |")
    print("| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
    middle = lambda values, form: format(statistics.median(values), form) if values[0] is not None else ""
    for w in WORKLOADS:
        for t in targets:
            rate, p50, p99, errors, cpu = zip(*samples[t, w])
            print(f"| {w} | {t} | {statistics.median(rate):,.0f} | {min(rate):,.0f} | {max(rate):,.0f} | "
                  f"{middle(p50, '.2f')} | {middle(p99, '.2f')} | {middle(cpu, '.0f')} | {sum(errors)} |")


main()
