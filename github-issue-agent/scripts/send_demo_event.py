"""Act like GitHub: sign an example event, send it, then check its job."""

import argparse
import hashlib
import hmac
import json
import time
from uuid import uuid4

import httpx

from app.config import PROJECT_ROOT, get_settings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--example", choices=["installation", "billing", "course-content", "access"], default="installation")
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--delivery-id", default=None, help="Reuse an ID to demonstrate duplicate handling.")
    args = parser.parse_args()
    settings = get_settings()
    if settings.github_write_enabled:
        parser.error("This local exercise requires GITHUB_WRITE_ENABLED=false. Use a real issue to test GitHub writes.")

    data = json.loads((PROJECT_ROOT / "examples" / f"{args.example}.json").read_text())
    data["repository"]["full_name"] = settings.github_repository
    body = json.dumps(data).encode("utf-8")
    secret = settings.webhook_secret.get_secret_value()
    signature = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    headers = {
        "Content-Type": "application/json",
        "X-GitHub-Event": "issues",
        "X-GitHub-Delivery": args.delivery_id or str(uuid4()),
        "X-Hub-Signature-256": signature,
    }
    with httpx.Client(base_url=args.url, timeout=10) as client:
        response = client.post("/webhooks/github", content=body, headers=headers)
        response.raise_for_status()
        receipt = response.json()
        print("Webhook receipt:", json.dumps(receipt, indent=2))
        for _ in range(60):
            response = client.get(receipt["status_url"], headers={"Authorization": f"Bearer {secret}"})
            response.raise_for_status()
            job = response.json()
            if job["status"] in ("completed", "failed"):
                print("Job result:", json.dumps(job, indent=2))
                if job["status"] == "failed":
                    raise SystemExit(1)
                return
            time.sleep(1)
        raise SystemExit("Job is still processing; check the job endpoint again later.")


if __name__ == "__main__":
    main()
