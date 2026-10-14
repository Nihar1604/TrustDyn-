"""Telemetry transport abstraction with in-memory default and optional Redis Pub/Sub adapter."""

import json
import logging
import threading
import time
import uuid
from abc import ABC, abstractmethod
from typing import Any, Callable, Dict, Optional

from app.schemas.telemetry_stream import TelemetryStreamEvent

logger = logging.getLogger("trust_orchestrator.telemetry.transport")


class BaseTelemetryTransport(ABC):
    """Abstract interface for distributed or process-local telemetry transport backends."""

    @abstractmethod
    def publish(self, event: TelemetryStreamEvent) -> bool:
        """Publish an event across the transport. Returns True if successfully transmitted."""
        pass

    @abstractmethod
    def set_external_event_handler(self, handler: Callable[[TelemetryStreamEvent], None]) -> None:
        """Register a callback for events received from external/remote workers."""
        pass

    @abstractmethod
    def get_status(self) -> Dict[str, Any]:
        """Return connectivity and health metadata for the transport."""
        pass

    @abstractmethod
    def close(self) -> None:
        """Gracefully close transport resources, background listeners, and sockets."""
        pass


class MemoryTelemetryTransport(BaseTelemetryTransport):
    """Process-local in-memory transport (default development & test mode)."""

    def __init__(self):
        self._handler: Optional[Callable[[TelemetryStreamEvent], None]] = None

    def publish(self, event: TelemetryStreamEvent) -> bool:
        return True

    def set_external_event_handler(self, handler: Callable[[TelemetryStreamEvent], None]) -> None:
        self._handler = handler

    def get_status(self) -> Dict[str, Any]:
        return {
            "transport": "memory",
            "connected": True,
            "degraded": False,
            "distributed": False,
        }

    def close(self) -> None:
        self._handler = None


class RedisTelemetryTransport(BaseTelemetryTransport):
    """Distributed Redis Pub/Sub telemetry transport with graceful degraded fallback and loop prevention.

    Design details:
    - Never blocks workflow execution indefinitely if Redis is unavailable or disconnected.
    - Annotates published events with an ephemeral `origin_worker_id` to strictly prevent publish-subscribe loops.
    - Validates incoming message schema before forwarding; discards malformed packets safely.
    - Exposes transparent connectivity status: reports degraded mode when Redis is unreachable.
    """

    def __init__(
        self,
        redis_url: str = "redis://localhost:6379/0",
        channel_name: str = "telemetry:stream:events",
        timeout_seconds: float = 2.0,
        degraded_fallback: bool = True,
        redis_client: Optional[Any] = None,
    ):
        self.redis_url = redis_url
        self.channel_name = channel_name
        self.timeout_seconds = timeout_seconds
        self.degraded_fallback = degraded_fallback
        self.worker_id = f"worker-{uuid.uuid4().hex[:8]}"

        self._handler: Optional[Callable[[TelemetryStreamEvent], None]] = None
        self._client = redis_client
        self._pubsub = None
        self._connected = False
        self._listener_thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()

        self._init_client()

    def _init_client(self) -> None:
        """Initialize Redis connection and subscriber listener thread."""
        if self._client is not None:
            self._connected = True
            return

        try:
            import redis

            self._client = redis.from_url(
                self.redis_url,
                socket_timeout=self.timeout_seconds,
                socket_connect_timeout=self.timeout_seconds,
                decode_responses=True,
            )
            # Test ping
            self._client.ping()
            self._connected = True
            self._start_listener()
            logger.info("Connected to Redis Pub/Sub on channel '%s'", self.channel_name)
        except Exception as exc:
            self._connected = False
            logger.warning(
                "Redis connection failed (%s: %s). Operating in degraded in-memory mode.",
                type(exc).__name__,
                exc,
            )
            if not self.degraded_fallback:
                raise

    def _start_listener(self) -> None:
        """Start daemon thread listening for messages published by other workers."""
        if not self._connected or not self._client:
            return

        def listener_worker():
            try:
                self._pubsub = self._client.pubsub()
                self._pubsub.subscribe(self.channel_name)
                for message in self._pubsub.listen():
                    if self._stop_event.is_set():
                        break
                    if not message or message.get("type") != "message":
                        continue

                    data = message.get("data")
                    if not data:
                        continue

                    try:
                        parsed = json.loads(data) if isinstance(data, str) else data
                        # Prevent publish-subscribe reflection loops from self
                        origin = parsed.get("origin_worker_id")
                        if origin == self.worker_id:
                            continue

                        # Extract clean payload and validate schema
                        event_payload = parsed.get("event")
                        if not event_payload or not isinstance(event_payload, dict):
                            logger.warning("Rejected malformed event packet from Redis: missing 'event' key")
                            continue

                        valid_event = TelemetryStreamEvent.model_validate(event_payload)
                        if self._handler:
                            self._handler(valid_event)
                    except Exception as err:
                        logger.warning("Rejected malformed or invalid Redis telemetry message: %s", err)
            except Exception as loop_err:
                logger.warning("Redis Pub/Sub listener disconnected: %s", loop_err)
                self._connected = False

        self._listener_thread = threading.Thread(target=listener_worker, daemon=True)
        self._listener_thread.start()

    def publish(self, event: TelemetryStreamEvent) -> bool:
        """Publish validated event to Redis Pub/Sub channel."""
        if not self._connected or not self._client:
            return False

        try:
            packet = {
                "origin_worker_id": self.worker_id,
                "published_at": time.time(),
                "event": event.model_dump(),
            }
            raw_json = json.dumps(packet)
            self._client.publish(self.channel_name, raw_json)
            return True
        except Exception as exc:
            logger.warning("Failed to publish event to Redis Pub/Sub (%s). Degraded mode engaged.", exc)
            self._connected = False
            return False

    def set_external_event_handler(self, handler: Callable[[TelemetryStreamEvent], None]) -> None:
        self._handler = handler

    def get_status(self) -> Dict[str, Any]:
        return {
            "transport": "redis",
            "connected": self._connected,
            "degraded": not self._connected,
            "distributed": True,
            "worker_id": self.worker_id,
            "channel": self.channel_name,
        }

    def close(self) -> None:
        """Close subscriber and Redis connection cleanly."""
        self._stop_event.set()
        try:
            if self._pubsub:
                self._pubsub.unsubscribe(self.channel_name)
                self._pubsub.close()
            if self._client:
                self._client.close()
        except Exception as exc:
            logger.debug("Error during Redis transport teardown: %s", exc)
        self._connected = False
