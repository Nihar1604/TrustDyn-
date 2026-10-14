"""In-memory and distributed publish/subscribe event bus for live telemetry streaming (Server-Sent Events).

Features:
- Thread-safe & non-blocking asynchronous event dispatch.
- Bounded event ring buffer for event replay on reconnect (Last-Event-ID).
- Bounded subscriber queues with automatic drop-oldest backpressure.
- Clean subscriber lifecycle management preventing memory leaks.
- Optional pluggable distributed transport (Redis Pub/Sub) with degraded fallback.
"""

import asyncio
import logging
from collections import deque
from typing import Any, Deque, Dict, List, Optional, Set

from app.core.config import settings
from app.schemas.telemetry_stream import TelemetryStreamEvent
from app.services.telemetry_transport import (
    BaseTelemetryTransport,
    MemoryTelemetryTransport,
    RedisTelemetryTransport,
)

logger = logging.getLogger("telemetry_event_bus")


class TelemetryEventBus:
    """Asynchronous event bus distributing runtime telemetry events to SSE clients and distributed transports."""

    def __init__(
        self,
        max_history: int = 150,
        max_queue_size: int = 100,
        transport: Optional[BaseTelemetryTransport] = None,
    ):
        self.max_history = max_history
        self.max_queue_size = max_queue_size
        self._history: Deque[TelemetryStreamEvent] = deque(maxlen=max_history)
        self._subscribers: Set[asyncio.Queue] = set()
        self._lock = asyncio.Lock()
        self.transport = transport or MemoryTelemetryTransport()
        self.transport.set_external_event_handler(self._on_remote_event)

    @property
    def subscriber_count(self) -> int:
        """Return the number of active connected subscribers."""
        return len(self._subscribers)

    def _dispatch_to_subscribers(self, event: TelemetryStreamEvent) -> None:
        """Dispatch event to all active subscriber queues with drop-oldest backpressure."""
        dead_subscribers: Set[asyncio.Queue] = set()
        for queue in list(self._subscribers):
            try:
                queue.put_nowait(event)
            except asyncio.QueueFull:
                # Bounded backpressure: drop oldest item and push the new one
                try:
                    _ = queue.get_nowait()
                except (asyncio.QueueEmpty, Exception):
                    pass
                try:
                    queue.put_nowait(event)
                except Exception as err:
                    logger.warning("Failed to enqueue event to subscriber after drop: %s", err)
                    dead_subscribers.add(queue)
            except Exception as err:
                logger.warning("Encountered broken subscriber queue: %s", err)
                dead_subscribers.add(queue)

        if dead_subscribers:
            for dead in dead_subscribers:
                self._subscribers.discard(dead)

    def _on_remote_event(self, event: TelemetryStreamEvent) -> None:
        """Callback executed when an event is received from an external distributed worker."""
        # Store in local bounded replay ring buffer
        self._history.append(event)
        # Dispatch to local subscribers (do not re-publish across transport to prevent reflection)
        self._dispatch_to_subscribers(event)

    def publish(self, event: TelemetryStreamEvent) -> None:
        """Publish a telemetry event to local history, local subscribers, and distributed transport."""
        # 1. Store in bounded replay ring buffer
        self._history.append(event)

        # 2. Dispatch to local subscribers
        self._dispatch_to_subscribers(event)

        # 3. Forward to distributed transport
        if self.transport:
            try:
                self.transport.publish(event)
            except Exception as exc:
                logger.warning("Distributed transport publish error: %s", exc)

    def publish_sync(
        self,
        event_type: str,
        payload: dict,
        workflow_id: Optional[str] = None,
        task_id: Optional[str] = None,
        agent_id: Optional[str] = None,
        correlation_id: Optional[str] = None,
    ) -> TelemetryStreamEvent:
        """Helper to construct and publish a TelemetryStreamEvent in one call."""
        event = TelemetryStreamEvent(
            event_type=event_type,
            workflow_id=workflow_id,
            task_id=task_id,
            agent_id=agent_id,
            correlation_id=correlation_id,
            payload=payload,
        )
        self.publish(event)
        return event

    async def register_subscriber(
        self,
        last_event_id: Optional[str] = None,
        replay_history: bool = True,
    ) -> asyncio.Queue:
        """Register a new SSE client subscriber and optionally replay recent events."""
        queue: asyncio.Queue = asyncio.Queue(maxsize=self.max_queue_size)

        async with self._lock:
            self._subscribers.add(queue)

        # Replay logic for client reconnection or initial state sync
        if replay_history and self._history:
            events_to_replay: List[TelemetryStreamEvent] = []
            if last_event_id:
                # Find events strictly newer than last_event_id
                found_id = False
                for ev in self._history:
                    if found_id:
                        events_to_replay.append(ev)
                    elif ev.event_id == last_event_id:
                        found_id = True
                # If last_event_id was expired from buffer, replay the entire buffer
                if not found_id:
                    events_to_replay = list(self._history)
            else:
                # For fresh connections, replay the last 25 events for initial context
                events_to_replay = list(self._history)[-25:]

            for ev in events_to_replay:
                try:
                    queue.put_nowait(ev)
                except asyncio.QueueFull:
                    break

        logger.debug(
            "Registered SSE subscriber. Total active subscribers: %d",
            len(self._subscribers),
        )
        return queue

    async def unregister_subscriber(self, queue: asyncio.Queue) -> None:
        """Unregister an SSE client queue when the connection closes."""
        async with self._lock:
            self._subscribers.discard(queue)
        logger.debug(
            "Unregistered SSE subscriber. Remaining subscribers: %d",
            len(self._subscribers),
        )

    def get_history(self, limit: int = 50) -> List[TelemetryStreamEvent]:
        """Retrieve recent events from the ring buffer."""
        items = list(self._history)
        return items[-limit:] if limit > 0 else items

    def get_status(self) -> Dict[str, Any]:
        """Return connectivity and subscriber status metadata."""
        transport_status = self.transport.get_status() if self.transport else {}
        return {
            "active_subscribers": len(self._subscribers),
            "history_buffer_depth": len(self._history),
            "max_history": self.max_history,
            **transport_status,
        }

    def clear(self) -> None:
        """Clear all subscribers and history (useful for test isolation)."""
        self._history.clear()
        self._subscribers.clear()


def create_telemetry_event_bus() -> TelemetryEventBus:
    """Factory creating TelemetryEventBus based on application configuration."""
    transport_type = getattr(settings, "telemetry_transport", "memory").lower()
    if transport_type == "redis":
        try:
            transport = RedisTelemetryTransport(
                redis_url=getattr(settings, "redis_url", "redis://localhost:6379/0"),
                channel_name=getattr(settings, "redis_telemetry_channel", "telemetry:stream:events"),
                timeout_seconds=getattr(settings, "redis_connection_timeout", 2.0),
                degraded_fallback=getattr(settings, "telemetry_degraded_fallback", True),
            )
        except Exception as exc:
            logger.warning("Failed to initialize Redis transport (%s). Falling back to Memory transport.", exc)
            transport = MemoryTelemetryTransport()
    else:
        transport = MemoryTelemetryTransport()

    return TelemetryEventBus(transport=transport)


# Global singleton event bus
telemetry_event_bus = create_telemetry_event_bus()
