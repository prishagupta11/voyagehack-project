import argparse
import json
import sys
import urllib.request


def main() -> int:
    parser = argparse.ArgumentParser(description="Smoke test deployed AI Travel Copilot API.")
    parser.add_argument("--api-url", default="http://localhost:8000")
    parser.add_argument("--token", default="")
    args = parser.parse_args()

    base = args.api_url.rstrip("/")
    with urllib.request.urlopen(f"{base}/health", timeout=10) as resp:
        health = json.loads(resp.read().decode("utf-8"))
        if resp.status != 200 or health.get("status") != "ok":
            print("Health check failed:", health, file=sys.stderr)
            return 1
        print("Health OK:", health)

    if args.token:
        req = urllib.request.Request(
            f"{base}/api/chat",
            data=json.dumps({"message": "Hello, help me plan Goa"}).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {args.token}",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            body = resp.read().decode("utf-8")
            if resp.status != 200 or "event: done" not in body:
                print("Chat smoke failed", file=sys.stderr)
                return 1
            print("Chat SSE OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
