#!/usr/bin/env python3
"""Find the remote game server IP for a running Windows game process.

This script is intended for Windows PCs. It inspects active TCP connections,
filters them by process name, and prints likely game server endpoints.
"""

from __future__ import annotations

import argparse
import csv
import socket
import subprocess
import sys
import time
from collections import defaultdict
from dataclasses import dataclass
from io import StringIO


@dataclass(frozen=True)
class Connection:
    protocol: str
    local: str
    remote: str
    state: str
    pid: int


def run_command(command: list[str]) -> str:
    """Run a command and return stdout as text."""
    try:
        completed = subprocess.run(
            command,
            check=True,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
    except FileNotFoundError as exc:
        raise RuntimeError(f"Command not found: {' '.join(command)}") from exc
    except subprocess.CalledProcessError as exc:
        stderr = exc.stderr.strip() if exc.stderr else "no stderr"
        raise RuntimeError(f"Command failed: {' '.join(command)} ({stderr})") from exc

    return completed.stdout


def load_pid_to_name() -> dict[int, str]:
    """Read process names from tasklist and map PID -> executable name."""
    output = run_command(["tasklist", "/FO", "CSV", "/NH"])
    reader = csv.reader(StringIO(output))

    pid_to_name: dict[int, str] = {}
    for row in reader:
        if len(row) < 2:
            continue
        name = row[0].strip()
        pid_text = row[1].strip().replace(",", "")
        if not pid_text.isdigit():
            continue
        pid_to_name[int(pid_text)] = name

    return pid_to_name


def parse_netstat() -> list[Connection]:
    """Parse active TCP/UDP sockets from `netstat -ano`."""
    output = run_command(["netstat", "-ano"])
    connections: list[Connection] = []

    for line in output.splitlines():
        stripped = line.strip()
        if not stripped.startswith(("TCP", "UDP")):
            continue

        parts = stripped.split()
        protocol = parts[0]

        if protocol == "TCP" and len(parts) >= 5:
            local, remote, state, pid_text = parts[1], parts[2], parts[3], parts[4]
        elif protocol == "UDP" and len(parts) >= 4:
            local, remote, state, pid_text = parts[1], parts[2], "", parts[3]
        else:
            continue

        if not pid_text.isdigit():
            continue

        connections.append(
            Connection(protocol=protocol, local=local, remote=remote, state=state, pid=int(pid_text))
        )

    return connections


def is_real_remote(remote: str) -> bool:
    """Return True for remote endpoints that look like routable targets."""
    if remote in {"*:*", "0.0.0.0:0", "[::]:0"}:
        return False

    host = remote.rsplit(":", 1)[0].strip("[]")
    if host in {"0.0.0.0", "::", "*"}:
        return False

    return True


def parse_host_port(endpoint: str) -> tuple[str, int]:
    """Split endpoint into host and port."""
    if endpoint.startswith("["):
        host, port_text = endpoint.rsplit("]:", 1)
        host = host.strip("[]")
    else:
        host, port_text = endpoint.rsplit(":", 1)
    return host, int(port_text)


def test_tcp_connection(endpoint: str, timeout: float) -> tuple[bool, str]:
    """Try connecting to endpoint and report result."""
    try:
        host, port = parse_host_port(endpoint)
        with socket.create_connection((host, port), timeout=timeout):
            return True, f"Connected to {host}:{port}"
    except Exception as exc:  # noqa: BLE001
        return False, f"Failed to connect to {endpoint} ({exc})"


def find_game_servers(process_name: str) -> dict[str, set[int]]:
    """Return a mapping of remote endpoint -> set of matching PIDs."""
    process_name = process_name.lower()
    pid_to_name = load_pid_to_name()
    matches: dict[str, set[int]] = defaultdict(set)

    for conn in parse_netstat():
        exe_name = pid_to_name.get(conn.pid, "").lower()
        if exe_name != process_name:
            continue

        if conn.protocol == "TCP" and conn.state not in {"ESTABLISHED", "SYN_SENT", "CLOSE_WAIT"}:
            continue

        if not is_real_remote(conn.remote):
            continue

        matches[conn.remote].add(conn.pid)

    return dict(matches)


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Find likely game server IP endpoints for a running Windows game process."
    )
    parser.add_argument("process", help="Process executable name (example: game.exe)")
    parser.add_argument(
        "--watch",
        type=float,
        default=0.0,
        help="Refresh every N seconds and keep monitoring (example: --watch 2)",
    )
    parser.add_argument(
        "--connect",
        action="store_true",
        help="Attempt a TCP connection test to each discovered remote endpoint.",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=2.0,
        help="Timeout in seconds for --connect checks.",
    )
    return parser


def print_results(matches: dict[str, set[int]], connect: bool, timeout: float) -> None:
    if not matches:
        print("No matching remote endpoints found yet.")
        return

    print("Discovered remote endpoints:")
    for endpoint in sorted(matches):
        pids = ", ".join(str(pid) for pid in sorted(matches[endpoint]))
        print(f"  - {endpoint}  (PID(s): {pids})")
        if connect:
            ok, message = test_tcp_connection(endpoint, timeout)
            status = "OK" if ok else "FAIL"
            print(f"      [{status}] {message}")


def main() -> int:
    parser = build_arg_parser()
    args = parser.parse_args()

    if sys.platform != "win32":
        print("This script is designed for Windows (tasklist/netstat format).", file=sys.stderr)
        return 2

    interval = args.watch

    try:
        while True:
            print("\n=== Scan ===")
            matches = find_game_servers(args.process)
            print_results(matches, connect=args.connect, timeout=args.timeout)

            if interval <= 0:
                break
            time.sleep(interval)
    except KeyboardInterrupt:
        print("\nStopped by user.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
