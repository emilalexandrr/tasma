"""Start Täsmä on this computer and open it in the browser."""

import argparse
import os
import socket
import sys
import threading
import webbrowser

import uvicorn

from data.seed_db import is_current, seed


def free(port):
    with socket.socket() as s:
        if os.name != "nt":
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind(("127.0.0.1", port))
            return True
        except OSError:
            return False


def main():
    p = argparse.ArgumentParser(description="Run Täsmä")
    p.add_argument("--port", type=int, help="default: first free from 8000")
    p.add_argument(
        "--reset", action="store_true", help="start again with fresh clients"
    )
    p.add_argument("--no-browser", action="store_true")
    p.add_argument("--mode", choices=["local", "live"], default="local")
    args = p.parse_args()
    ports = [args.port] if args.port else range(8000, 8020)
    port = next((p for p in ports if free(p)), None)
    if port is None:
        sys.exit("The port is already in use. Choose another, for example --port 8050")
    os.environ["MODE"] = args.mode
    if args.reset or not is_current():
        seed()
    url = f"http://127.0.0.1:{port}"
    print(f"Täsmä is open at {url}  (Ctrl+C stops it)")
    if not args.no_browser:
        threading.Timer(1.2, webbrowser.open, [url]).start()
    uvicorn.run("core.api:app", host="127.0.0.1", port=port, log_level="warning")


if __name__ == "__main__":
    main()
