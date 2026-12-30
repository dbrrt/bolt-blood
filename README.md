<h1 align="center">bolt-blood</h1>

<p align="center">
<b>An HTTP/1.1 server library for Blood.</b>
</p>

<p align="center">
<a href="#install">Install</a> ·
<a href="#features">Features</a> ·
<a href="#usage">Usage</a> ·
<a href="#build-from-source">Build from source</a> ·
<a href="#benchmarks">Benchmarks</a>
</p>

```rust
namespace hello

fn hello(_: bolt.app.Request, mut resp: bolt.response.Response, _: bolt.app.Params) {
    resp.text(b"Hello, World!")
}

fn app() -> bolt.app.App {
    let a = bolt.app.App.new()
    a.route(.Get, b"/", hello)
    a
}

pub fn main() needs { std.sys.Net, std.sys.Unix, std.sys.Poll, std.sys.Clock, std.os.Libc } fails { std.sys.IoError } {
    provide { std.tasks.PoolTasks } {
        bolt.server.serve(std.sys.SocketAddr.localhost(8080), bolt.conn.Limits {}, app)?
    }
}
```

## Install

Blood v0.0.28. The package is experimental and has no release yet, so pin a commit.

```bash
blood pkg add github:dbrrt/bolt-blood@886f761133d5dcc07ff2cd7b78fc460085bd3870 --name bolt \
  --allow-ffi --caps Clock,Env,Net,Scheduler,Stdio
```

Then add `ffi: Ffi {}` to your own `package.blood`.

## Features

- **Routes.** Match exact paths, `:name` segments, and `*name` for the rest of a path.
- **Middleware.** Run code before every route, and answer early when you need to.
- **Strict parsing.** Ambiguous requests are refused before your handler runs.
- **Bounded.** Request size, body size, idle time, and connections all have a limit you can set.
- **One worker per CPU.** Each worker builds its own `App`.

It serves HTTP/1.1 only. For HTTP/2, HTTP/3, TLS, gRPC, or WebSocket, use [Bolt](https://github.com/dbrrt/bolt), the Zig library this one follows.

## Usage

```rust
fn auth(req: bolt.app.Request, mut resp: bolt.response.Response, next: bolt.app.Next) {
    if (req.header(b"authorization") ?? b"").len == 0 {
        resp.status = 401
        return
    }
    next.run(req, mut resp)
}

fn user(_: bolt.app.Request, mut resp: bolt.response.Response, params: bolt.app.Params) {
    resp.text(params.get(b"id") ?? b"")
}

fn app() -> bolt.app.App {
    let a = bolt.app.App.new()
    a.middleware.push(auth)
    a.route(.Get, b"/users/:id", user)
    a
}
```

Set limits by name, as in `bolt.conn.Limits { workers: 4 }`.

| Name | What it does |
| --- | --- |
| `max_head` | Largest request line and headers, 8 KiB by default |
| `max_body` | Largest request body, 1 MiB by default |
| `extended_methods` | Accepts `PUT`, `DELETE`, `OPTIONS`, and `PATCH`, off by default |
| `idle_timeout_ms` | How long an unfinished request may wait, 60 seconds by default |
| `workers` | Number of workers, one per CPU by default |
| `max_connections` | Open connections per worker, 512 by default |

## Build from source

Run these from a checkout.

```bash
blood test
blood build bolt.main -o bin/bolt-blood --release
./bin/bolt-blood --port 8080
curl -sS http://127.0.0.1:8080/plaintext       # Hello, World!
```

| Task | Description |
| --- | --- |
| `blood test` | Run the tests |
| `bench/run.py` | Build this library and Bolt, then measure both |

## Benchmarks

Each cell is the median requests per second for a small 200 response over 7 runs on one Mac, which is a sample and not a ranking. [Method and full results](bench/README.md).

| Target | plain keep | doc keep | plain pipe | doc pipe | browser pipe |
| --- | ---: | ---: | ---: | ---: | ---: |
| bolt-blood 0.1.0 | 192,425 | 194,072 | 1,537,557 | 1,542,379 | 1,920,555 |
| bolt 0.0.4 | 194,190 | 194,401 | 1,534,501 | 1,533,733 | 2,220,288 |

`keep` is one request at a time and `pipe` is eight at once. `plain` is text and `doc` is JSON. `browser pipe` sends 128 requests at once with the headers a browser sends. The first four columns are a tie. bolt is 16% faster on the last.
