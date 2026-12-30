// Sends /plaintext requests 128 at a time, so parsing weighs more than system calls.
// Bolt v0.0.4 stalls or closes once a batch of responses passes its 16 KiB write buffer, so not more.
// usage: deep PORT CONNECTIONS SECONDS minimal|browser
// Prints the number of requests answered. Exits 1 on any other status or length.
#include <arpa/inet.h>
#include <netinet/in.h>
#include <netinet/tcp.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <time.h>
#include <unistd.h>

#define DEPTH 128
#define MAX_CONNECTIONS 64

static const char MINIMAL[] = "GET /plaintext HTTP/1.1\r\nHost: localhost\r\n\r\n";
static const char BROWSER[] =
    "GET /plaintext HTTP/1.1\r\n"
    "Host: localhost:8080\r\n"
    "User-Agent: Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0 Safari/537.36\r\n"
    "Accept: text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8\r\n"
    "Accept-Language: en-US,en;q=0.5\r\n"
    "Accept-Encoding: gzip, deflate, br\r\n"
    "Connection: keep-alive\r\n"
    "Cookie: session=0123456789abcdef0123456789abcdef; theme=dark\r\n\r\n";

static char batch[DEPTH * sizeof BROWSER];
static size_t batch_len, response_len;
static int port, seconds;

static void die(const char *why) {
    fprintf(stderr, "deep: %s\n", why);
    exit(1);
}

static double now(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return t.tv_sec + t.tv_nsec / 1e9;
}

static int dial(void) {
    int fd = socket(AF_INET, SOCK_STREAM, 0), on = 1;
    setsockopt(fd, IPPROTO_TCP, TCP_NODELAY, &on, sizeof on);
    struct sockaddr_in a = {.sin_family = AF_INET, .sin_port = htons(port)};
    a.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    if (connect(fd, (struct sockaddr *)&a, sizeof a)) die("cannot connect");
    return fd;
}

static void send_all(int fd, const char *bytes, size_t len) {
    while (len > 0) {
        ssize_t n = write(fd, bytes, len);
        if (n <= 0) die("write failed");
        bytes += n;
        len -= n;
    }
}

static void *client(void *count) {
    int fd = dial();
    char *buf = malloc(1 << 18);
    long done = 0;
    double end = now() + seconds;
    while (now() < end) {
        send_all(fd, batch, batch_len);
        size_t got = 0, want = response_len * DEPTH;
        while (got < want) {
            ssize_t n = read(fd, buf, 1 << 18);
            if (n <= 0) die("closed early");
            if (got == 0 && memcmp(buf, "HTTP/1.1 200", 12)) die("not a 200");
            got += n;
        }
        if (got != want) die("wrong length");
        done += DEPTH;
    }
    close(fd);
    free(buf);
    *(long *)count = done;
    return NULL;
}

int main(int argc, char **argv) {
    if (argc != 5) die("usage: deep PORT CONNECTIONS SECONDS minimal|browser");
    port = atoi(argv[1]);
    int connections = atoi(argv[2]);
    seconds = atoi(argv[3]);
    if (connections < 1 || connections > MAX_CONNECTIONS) die("1 to 64 connections");
    const char *request = strcmp(argv[4], "browser") ? MINIMAL : BROWSER;
    size_t len = strlen(request);
    for (int i = 0; i < DEPTH; i++) memcpy(batch + i * len, request, len);
    batch_len = len * DEPTH;

    // One request alone gives the response length.
    int fd = dial();
    char one[4096];
    send_all(fd, request, len);
    usleep(100000);
    ssize_t n = read(fd, one, sizeof one);
    if (n <= 0) die("no response");
    response_len = n;
    close(fd);

    pthread_t threads[MAX_CONNECTIONS];
    long counts[MAX_CONNECTIONS], total = 0;
    for (int i = 0; i < connections; i++) pthread_create(&threads[i], NULL, client, &counts[i]);
    for (int i = 0; i < connections; i++) {
        pthread_join(threads[i], NULL);
        total += counts[i];
    }
    printf("%ld\n", total);
    return 0;
}
