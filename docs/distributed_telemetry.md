# Distributed Telemetry Transport

## 1. Motivation and Overview

Prior to Day 27, `TelemetryEventBus` operated purely as a process-local in-memory publish/subscribe mechanism. While ideal for single-node deployments and offline testing, multi-worker architectures (e.g. running multiple Uvicorn workers behind a load balancer) resulted in isolated event streams where events produced by Worker A were invisible to SSE clients connected to Worker B.

The Day 27 Distributed Telemetry Transport subsystem introduces a pluggable transport abstraction:
- **Default In-Memory Transport**: Process-local, zero external dependencies, 100% offline.
- **Optional Redis Pub/Sub Transport**: Broadcasts structured events across distributed workers via a shared Redis message broker, with automatic degraded fallback to in-memory mode if Redis is offline.

---

## 2. Architecture & Event Flow

```
[Worker 1 Orchestrator]                       [Worker 2 Orchestrator]
          |                                             |
          v                                             v
[TelemetryEventBus (Local)]                   [TelemetryEventBus (Local)]
  |-- Local Ring Buffer                         |-- Local Ring Buffer
  |-- Local SSE Subscribers                     |-- Local SSE Subscribers
  |                                             |
  v (publish)                                   v (publish)
+-----------------------------------------------------------------------+
|                       Redis Pub/Sub Channel                           |
|                      "telemetry:stream:events"                        |
+-----------------------------------------------------------------------+
        | (subscribed)                                | (subscribed)
        v                                             v
  [Worker 1 Listener]                           [Worker 2 Listener]
  - Filter: origin_worker_id == self?           - Filter: origin_worker_id == self?
    (Discard loopback packet)                     (Forward remote event to SSE)
```

---

## 3. Guarantees and Design Boundaries

### A. Publish-Subscribe Reflection Loop Prevention
Each worker instance generates an ephemeral UUID (`worker_id = worker-<hash>`). Messages published to Redis carry this metadata:
```json
{
  "origin_worker_id": "worker-a1b2c3d4",
  "published_at": 1728612000.12,
  "event": {
    "schema_version": "1.0",
    "event_id": "uuid",
    "event_type": "workflow.started",
    ...
  }
}
```
When a worker's listener thread receives a message from Redis, it checks `origin_worker_id`. If the message originated from itself, it is discarded immediately, preventing event amplification and reflection loops.

### B. Graceful Degradation (Zero Blockage Guarantee)
Telemetry operations must **never block or abort workflow execution**:
- If Redis disconnects, timeouts, or fails to connect, the transport immediately engages **degraded in-memory fallback**.
- Events continue to be recorded in the local ring buffer and delivered to local SSE clients.
- Status is reported transparently as `{"transport": "redis", "connected": false, "degraded": true}`.

### C. Replay Semantics and Delivery Guarantees
- **No Durable Storage Claim**: Redis Pub/Sub provides at-most-once ephemeral message delivery, **not** persistent durable messaging.
- **Local Replay**: SSE reconnect replay (`Last-Event-ID`) operates against the local worker's in-memory ring buffer (default 150 events).
- If a client reconnects to a worker that does not retain historical events prior to the reconnect window, historical events beyond the ring buffer capacity cannot be replayed via Redis Pub/Sub alone.

---

## 4. Configuration Reference

All settings are configured via environment variables or `.env` files:

| Variable | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `TELEMETRY_TRANSPORT` | `string` | `memory` | Active transport backend: `memory` or `redis`. |
| `REDIS_URL` | `string` | `redis://localhost:6379/0` | Connection URL for Redis server. |
| `REDIS_TELEMETRY_CHANNEL` | `string` | `telemetry:stream:events` | Redis Pub/Sub broadcast channel. |
| `REDIS_CONNECTION_TIMEOUT` | `float` | `3.0` | Socket connect and read timeout in seconds. |
| `REDIS_RECONNECT_ATTEMPTS` | `int` | `3` | Maximum retry attempts before declaring degraded state. |
| `TELEMETRY_DEGRADED_FALLBACK` | `bool` | `true` | Fall back to local memory if Redis is unreachable. |

---

## 5. Verification Suite

Tested in `backend/tests/test_day27_distributed_telemetry.py` (12 passing tests, 1 skipped):
- Event serialization and deserialization.
- Valid message propagation with packet framing.
- Malformed packet and invalid schema rejection.
- Multi-queue subscriber isolation.
- Workflow and step ID attribution preservation.
- Redis disconnect recovery and degraded status reporting.
- Clean shutdown of pubsub and socket resources.
- Drop-oldest queue backpressure under high volume.
- Prevention of self-origin reflection loops.
- In-memory compatibility when Redis is unconfigured.
- Live Redis integration test (skipped when `LIVE_REDIS_URL` is not set).
