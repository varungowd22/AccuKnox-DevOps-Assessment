#!/usr/bin/env python3
"""System health check (Python standard library only).

Reports load average, memory usage, and disk usage, and exits with a
non-zero status when a configured threshold is exceeded, so it can be
used from cron, CI, or monitoring wrappers.

Examples:
    python3 system_health.py
    python3 system_health.py --disk-path / --memory-threshold 90
    python3 system_health.py --json
"""

import argparse
import json
import os
import platform
import shutil
import sys


def memory_usage():
    """Return (total, available, used_percent) in bytes, or None."""
    try:
        info = {}
        with open("/proc/meminfo", encoding="utf-8") as handle:
            for line in handle:
                key, _, rest = line.partition(":")
                parts = rest.split()
                if parts:
                    info[key] = int(parts[0]) * 1024  # values are in kB
        total = info["MemTotal"]
        available = info.get("MemAvailable", info.get("MemFree", 0))
    except (OSError, KeyError, ValueError):
        return None
    used_percent = round(100 * (total - available) / total, 1) if total else 0.0
    return total, available, used_percent


def uptime_seconds():
    try:
        with open("/proc/uptime", encoding="utf-8") as handle:
            return int(float(handle.read().split()[0]))
    except (OSError, ValueError, IndexError):
        return None


def gib(num_bytes):
    return round(num_bytes / (1024 ** 3), 2)


def collect(disk_path):
    load1, load5, load15 = os.getloadavg() if hasattr(os, "getloadavg") else (None,) * 3
    disk = shutil.disk_usage(disk_path)
    memory = memory_usage()
    return {
        "hostname": platform.node(),
        "platform": platform.platform(),
        "uptime_seconds": uptime_seconds(),
        "cpu_count": os.cpu_count(),
        "load_average": {"1m": load1, "5m": load5, "15m": load15},
        "memory": None if memory is None else {
            "total_gib": gib(memory[0]),
            "available_gib": gib(memory[1]),
            "used_percent": memory[2],
        },
        "disk": {
            "path": disk_path,
            "total_gib": gib(disk.total),
            "free_gib": gib(disk.free),
            "used_percent": round(100 * disk.used / disk.total, 1) if disk.total else 0.0,
        },
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--disk-path", default="/", help="filesystem to check (default: /)")
    parser.add_argument("--memory-threshold", type=float, default=90.0,
                        help="fail if memory used %% exceeds this (default: 90)")
    parser.add_argument("--disk-threshold", type=float, default=90.0,
                        help="fail if disk used %% exceeds this (default: 90)")
    parser.add_argument("--load-threshold", type=float, default=None,
                        help="fail if 1-minute load per CPU exceeds this (default: off)")
    parser.add_argument("--json", action="store_true", help="print JSON instead of text")
    args = parser.parse_args(argv)

    report = collect(args.disk_path)
    problems = []
    if report["memory"] and report["memory"]["used_percent"] > args.memory_threshold:
        problems.append(f"memory {report['memory']['used_percent']}% > {args.memory_threshold}%")
    if report["disk"]["used_percent"] > args.disk_threshold:
        problems.append(f"disk {report['disk']['used_percent']}% > {args.disk_threshold}%")
    if args.load_threshold is not None and report["load_average"]["1m"] is not None:
        per_cpu = report["load_average"]["1m"] / max(report["cpu_count"] or 1, 1)
        if per_cpu > args.load_threshold:
            problems.append(f"load/CPU {per_cpu:.2f} > {args.load_threshold}")
    report["status"] = "critical" if problems else "ok"
    report["problems"] = problems

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        load = report["load_average"]
        print(f"Host: {report['hostname']} ({report['platform']})")
        print(f"Uptime: {report['uptime_seconds']}s  CPUs: {report['cpu_count']}")
        print(f"Load average (1/5/15m): {load['1m']}, {load['5m']}, {load['15m']}")
        if report["memory"]:
            m = report["memory"]
            print(f"Memory: {m['used_percent']}% used ({m['available_gib']} GiB available of {m['total_gib']} GiB)")
        d = report["disk"]
        print(f"Disk {d['path']}: {d['used_percent']}% used ({d['free_gib']} GiB free of {d['total_gib']} GiB)")
        print("Status:", report["status"].upper(), "- " + "; ".join(problems) if problems else "")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
