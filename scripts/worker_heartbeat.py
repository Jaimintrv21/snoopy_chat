"""Snoopy Chat — Worker node heartbeat client.
Sends periodic heartbeats to the main PC's check-in listener.

Usage:
    python scripts/worker_heartbeat.py --main-ip 192.168.1.100
    python scripts/worker_heartbeat.py --main-ip 192.168.1.100 --code abc123 --name "Living Room PC"

The pairing code is shown in the main PC's admin panel under Connector.
"""
import argparse
import json
import platform
import socket
import sys
import time
import uuid
from pathlib import Path

HEARTBEAT_INTERVAL = 10
STATE_FILE = Path(__file__).resolve().parent.parent / "runtime" / "worker_state.json"


def get_local_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def get_ollama_models(ollama_host: str) -> tuple[list[str], list[str]]:
    import httpx
    try:
        r = httpx.get(f"{ollama_host}/api/tags", timeout=5)
        data = r.json()
        models = [m["name"] for m in data.get("models", [])]
        return models, []
    except Exception:
        return [], []


def get_loaded_models(ollama_host: str) -> list[str]:
    import httpx
    try:
        r = httpx.get(f"{ollama_host}/api/ps", timeout=5)
        data = r.json()
        return [m["name"] for m in data.get("models", [])]
    except Exception:
        return []


def load_state() -> dict:
    if STATE_FILE.exists():
        try:
            return json.loads(STATE_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


def save_state(state: dict) -> None:
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")


def send_heartbeat(
    main_ip: str,
    main_port: int,
    node_id: str,
    name: str,
    local_ip: str,
    ollama_port: int,
    code: str,
    token: str,
    models: list[str],
    loaded: list[str],
) -> dict:
    import httpx
    payload = {
        "nodeId": node_id,
        "name": name,
        "ip": local_ip,
        "port": ollama_port,
        "models": models,
        "loaded": loaded,
        "events": [],
    }
    if code:
        payload["code"] = code
    if token:
        payload["token"] = token

    r = httpx.post(
        f"http://{main_ip}:{main_port}/nodes/heartbeat",
        json=payload,
        timeout=10,
    )
    return r.json()


def main() -> None:
    parser = argparse.ArgumentParser(description="Snoopy Chat worker heartbeat")
    parser.add_argument("--main-ip", required=True, help="IP address of the main Snoopy Chat PC")
    parser.add_argument("--main-port", type=int, default=8765, help="Check-in listener port (default: 8765)")
    parser.add_argument("--ollama-port", type=int, default=11436, help="Local Ollama port (default: 11436)")
    parser.add_argument("--name", default="", help="Name for this worker PC")
    parser.add_argument("--code", default="", help="Pairing code from the main PC's admin panel")
    args = parser.parse_args()

    state = load_state()
    node_id = state.get("node_id", str(uuid.uuid4()))
    token = state.get("token", "")
    name = args.name or state.get("name", platform.node() or "Worker")
    code = args.code or state.get("code", "")
    local_ip = get_local_ip()
    ollama_host = f"http://127.0.0.1:{args.ollama_port}"

    state["node_id"] = node_id
    state["name"] = name
    if code:
        state["code"] = code
    save_state(state)

    print(f"Snoopy Chat Worker — {name}")
    print(f"  Node ID:     {node_id[:12]}...")
    print(f"  Local IP:    {local_ip}")
    print(f"  Ollama:      {ollama_host}")
    print(f"  Main PC:     {args.main_ip}:{args.main_port}")
    if code:
        print(f"  Pairing code: {code}")
    print()

    status = "starting"
    consecutive_errors = 0

    while True:
        try:
            models, _ = get_ollama_models(ollama_host)
            loaded = get_loaded_models(ollama_host)

            if not models:
                print(f"[{time.strftime('%H:%M:%S')}] WARNING: Ollama has no models — pull some first")

            result = send_heartbeat(
                args.main_ip, args.main_port,
                node_id, name, local_ip, args.ollama_port,
                code, token, models, loaded,
            )

            new_status = result.get("status", "unknown")
            new_token = result.get("token", "")

            if new_token and new_token != token:
                token = new_token
                state["token"] = token
                save_state(state)

            if new_status != status:
                status = new_status
                if status == "approved":
                    print(f"[{time.strftime('%H:%M:%S')}] APPROVED — connected to main PC")
                elif status == "pending":
                    print(f"[{time.strftime('%H:%M:%S')}] PENDING — waiting for admin approval on main PC")
                elif status == "rejected":
                    print(f"[{time.strftime('%H:%M:%S')}] REJECTED — check pairing code or ask admin")
                elif status == "disabled":
                    print(f"[{time.strftime('%H:%M:%S')}] DISABLED — admin has disabled this node")
                else:
                    print(f"[{time.strftime('%H:%M:%S')}] Status: {status}")
            elif status == "approved":
                print(f"[{time.strftime('%H:%M:%S')}] OK — {len(models)} models, {len(loaded)} loaded", end="\r")

            consecutive_errors = 0

        except KeyboardInterrupt:
            print(f"\n[{time.strftime('%H:%M:%S')}] Stopped.")
            break
        except Exception as e:
            consecutive_errors += 1
            if consecutive_errors <= 3 or consecutive_errors % 10 == 0:
                print(f"[{time.strftime('%H:%M:%S')}] ERROR: {e}")

        time.sleep(HEARTBEAT_INTERVAL)


if __name__ == "__main__":
    main()
