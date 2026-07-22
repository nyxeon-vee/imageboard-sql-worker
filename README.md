# imageboard-sql-worker

The consuming end of the belt. Pulls {name, s3_key} claim-check messages
from SQS and inserts them into Postgres. No Service, no HTTP, no ingress —
compare its k8s/deployment.yaml with the backend's to see what a
"nothing-calls-me" workload looks like.

Reliability model: receive -> process -> delete. Crash before delete and
SQS re-delivers after the visibility timeout; poison messages land in the
DLQ the platform module created automatically. Delivery is at-least-once,
so the handler is safe to repeat.

Fun experiment: `kubectl scale deploy/imageboard-sql-worker --replicas=0`,
upload a few images (they 404 on read!), scale back to 1, watch the
backlog drain and the images appear. That's eventual consistency.
