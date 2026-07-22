"""
imageboard-sql-worker — the assembler at the consuming end of the belt.

Nothing calls this machine. It has no Service, no ingress, no HTTP port.
It pulls work off SQS at its own crafting speed:

    while True:
        receive -> process (INSERT into Postgres) -> delete

The receive/delete split is the whole reliability story:
  - receive makes the message INVISIBLE (not gone) for visibility_timeout secs
  - if we crash before delete, the message REAPPEARS and gets retried
  - delete only after the durable write succeeded = at-least-once delivery
At-least-once means duplicates are possible; the INSERT is harmless to
repeat here (two rows, latest wins on read). Real systems make handlers
idempotent on purpose — that property is why this design is safe.
"""

import os
import json
import time
import signal
import sys

import boto3
import psycopg2

DATABASE_URL = os.environ.get("DATABASE_URL", "postgresql://imageboard:imageboard@localhost:5432/imageboard")
SQS_QUEUE_URL = os.environ.get("SQS_QUEUE_URL", "")
AWS_ENDPOINT_URL = os.environ.get("AWS_ENDPOINT_URL") or None

_running = True


def _shutdown(signum, frame):
    # k8s sends SIGTERM before killing a pod (rolling updates, scale-down).
    # Finish the message in hand, then exit clean — no half-processed work.
    global _running
    _running = False
    print("SIGTERM received, finishing current message then exiting...", flush=True)


signal.signal(signal.SIGTERM, _shutdown)
signal.signal(signal.SIGINT, _shutdown)


def sqs_client():
    return boto3.client("sqs", endpoint_url=AWS_ENDPOINT_URL)


def handle_message(body: dict) -> None:
    """The actual craft: link name -> s3_key in the chest bank."""
    with psycopg2.connect(DATABASE_URL) as conn, conn.cursor() as cur:
        cur.execute(
            "INSERT INTO images (name, s3_key) VALUES (%s, %s)",
            (body["name"], body["s3_key"]),
        )
    print(f"linked image {body['name']!r} -> {body['s3_key']}", flush=True)


def main() -> None:
    sqs = sqs_client()
    print(f"worker consuming {SQS_QUEUE_URL}", flush=True)
    while _running:
        # Long polling: SQS holds the connection up to 10s waiting for work.
        # Cheap idle loop instead of hammering the API every millisecond.
        resp = sqs.receive_message(
            QueueUrl=SQS_QUEUE_URL, MaxNumberOfMessages=1, WaitTimeSeconds=10
        )
        for msg in resp.get("Messages", []):
            try:
                handle_message(json.loads(msg["Body"]))
            except Exception as exc:
                # Do NOT delete: message becomes visible again after the
                # visibility timeout and is retried; after max_receive_count
                # failures the platform module's DLQ catches it.
                print(f"failed, will retry via SQS: {exc}", file=sys.stderr, flush=True)
                continue
            sqs.delete_message(
                QueueUrl=SQS_QUEUE_URL, ReceiptHandle=msg["ReceiptHandle"]
            )
    print("worker stopped.", flush=True)


if __name__ == "__main__":
    # Small startup grace so postgres/localstack settle in local clusters.
    time.sleep(2)
    main()
