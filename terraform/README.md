# Why is this (almost) empty?

Deliberate lesson in RESOURCE OWNERSHIP. The worker consumes the
`imageboard-uploads` queue but does not own it — the queue's lifecycle belongs
to imageboard-backend/terraform, because the backend is its producer and the
queue exists to serve the backend's write path.

Rule of thumb: a shared resource is owned by exactly ONE repo (usually the
producer, or the platform for truly shared things like the DB). Consumers
reference it by name/URL via env vars. Two repos both declaring the same
queue in Terraform = two sources of truth = drift and pain.

If the worker someday needs infrastructure of its own (e.g. a KEDA scaler,
its own DLQ alarm), it would be claimed here, using platform modules.
