#!/usr/bin/env python3
"""Application HTTP health check (Python standard library only).

Polls a URL with retries and exits 0 only when the expected HTTP status
is returned, so it can gate deployments or run from cron/CI.

Examples:
    python3 app_health_checker.py
    python3 app_health_checker.py --url http://localhost:4499 --retries 5
    python3 app_health_checker.py --url https://wisecow.local --insecure
"""

import argparse
import ssl
import sys
import time
import urllib.error
import urllib.request


def check_once(url, timeout, insecure):
    """Return (status, elapsed_seconds, error). status is None on failure."""
    context = ssl._create_unverified_context() if insecure else None
    request = urllib.request.Request(url, headers={"User-Agent": "app-health-checker/1.0"})
    started = time.monotonic()
    try:
        with urllib.request.urlopen(request, timeout=timeout, context=context) as response:
            response.read(1024)
            return response.status, time.monotonic() - started, None
    except urllib.error.HTTPError as exc:  # server responded, just not 2xx
        return exc.code, time.monotonic() - started, str(exc)
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return None, time.monotonic() - started, str(exc)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--url", default="http://localhost:4499",
                        help="URL to check (default: http://localhost:4499)")
    parser.add_argument("--expected-status", type=int, default=200,
                        help="HTTP status considered healthy (default: 200)")
    parser.add_argument("--timeout", type=float, default=5.0,
                        help="per-request timeout in seconds (default: 5)")
    parser.add_argument("--retries", type=int, default=3,
                        help="number of attempts before giving up (default: 3)")
    parser.add_argument("--interval", type=float, default=2.0,
                        help="seconds to wait between attempts (default: 2)")
    parser.add_argument("--insecure", action="store_true",
                        help="skip TLS certificate verification (self-signed certs)")
    args = parser.parse_args(argv)

    for attempt in range(1, args.retries + 1):
        status, elapsed, error = check_once(args.url, args.timeout, args.insecure)
        if status == args.expected_status:
            print(f"UP {args.url} -> {status} in {elapsed:.2f}s (attempt {attempt})")
            return 0
        detail = f"status={status}" if status is not None else f"error={error}"
        print(f"attempt {attempt}/{args.retries}: {args.url} {detail} ({elapsed:.2f}s)")
        if attempt < args.retries:
            time.sleep(args.interval)
    print(f"DOWN {args.url} after {args.retries} attempt(s)")
    return 1


if __name__ == "__main__":
    sys.exit(main())
