"""
MQTT Listener — subscribes to Frigate events and routes them to the appropriate pipeline.

Event flow:
  Frigate → MQTT topic frigate/events → listener → route by event type
  → face pipeline (person) | alpr pipeline (car/motorcycle/truck)
"""
import asyncio
import json
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import httpx
import paho.mqtt.client as mqtt
from loguru import logger
from sqlalchemy import select

from config import settings
from database import AsyncSessionLocal
from models.events import DetectionEvent, FaceRecognition, PlateRecognition, WatchlistPlate
from pipelines import process_person_event, process_vehicle_event
from sse_manager import push_event


VEHICLE_TYPES = {"car", "motorcycle", "truck"}


async def _download_snapshot(event_id: str) -> str | None:
    """
    Download snapshot from Frigate HTTP API and save to a temp file.
    More reliable than depending on a direct file path.
    Returns the temp file path, or None on failure.
    """
    url = f"{settings.frigate_api_url}/api/events/{event_id}/snapshot.jpg"
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(url, params={"crop": 1, "quality": 85})
            if resp.status_code != 200:
                logger.warning("Snapshot not available for event {}: HTTP {}", event_id, resp.status_code)
                return None
            # Save to a persistent temp file (not auto-deleted) so the pipeline can read it
            tmp = tempfile.NamedTemporaryFile(suffix=".jpg", delete=False, prefix=f"frigate_{event_id}_")
            tmp.write(resp.content)
            tmp.close()
            return tmp.name
    except Exception as e:
        logger.error("Failed to download snapshot for event {}: {}", event_id, e)
        return None


async def _handle_event(payload: dict) -> None:
    """Process a single event from Frigate."""
    event_type = payload.get("type")         # 'new', 'update', 'end'
    after = payload.get("after", {})
    label = after.get("label", "")           # 'person', 'car', etc.
    event_id = after.get("id", "")
    camera = after.get("camera", "")
    score = after.get("top_score", 0.0)

    # Only process 'end' events — at that point Frigate has the best snapshot
    if event_type != "end":
        return

    if not event_id:
        return

    has_snapshot = after.get("has_snapshot", False)
    logger.info("Event END — camera: {}, label: {}, id: {}, has_snapshot: {}", camera, label, event_id, has_snapshot)

    snapshot_path = None
    if has_snapshot:
        snapshot_path = await _download_snapshot(event_id)
        if not snapshot_path:
            logger.warning("Event {} — snapshot present but download failed", event_id)
    else:
        logger.debug("Event {} — no snapshot, skipping download", event_id)

    watchlist_hit = False
    matched_name: str | None = None

    async with AsyncSessionLocal() as db:
        # Save event to database
        event = DetectionEvent(
            event_id=event_id,
            camera=camera,
            event_type=label,
            detected_at=datetime.now(timezone.utc),
            snapshot_path=snapshot_path,
            extra={
                "score": score,
                "region": after.get("region"),
                "box": after.get("box"),
            },
        )
        db.add(event)
        await db.flush()

        if label == "person":
            result = await process_person_event(snapshot_path or "")
            faces = result.get("faces", [])
            if not faces:
                logger.debug("Event {} — no faces detected in snapshot", event_id)
            for face in faces:
                person = face.get("person") or {}
                is_watchlist = person.get("category") in ("blacklist", "watchlist")
                matched = face.get("matched", False)
                face_score = face.get("score", 0.0)
                name = person.get("name", "Unknown") if matched else "—"

                if matched:
                    logger.info("FACE MATCH — {} (score: {:.2f}, category: {}) on camera {}",
                                name, face_score, person.get("category", "?"), camera)
                    matched_name = name
                else:
                    logger.debug("Face not recognized (score: {:.2f}) on camera {}", face_score, camera)

                if is_watchlist:
                    watchlist_hit = True
                    logger.warning("⚠ WATCHLIST ALERT — {} detected on camera {}!", name, camera)

                rec = FaceRecognition(
                    event_id=event_id,
                    matched_person_id=person.get("person_id"),
                    confidence=face_score,
                    is_watchlist=is_watchlist,
                )
                db.add(rec)

        elif label in VEHICLE_TYPES:
            result = await process_vehicle_event(snapshot_path)
            for plate_info in result.get("plates", []):
                plate_text = plate_info.get("plate", "")
                # Check if the plate is on the watchlist
                stmt = select(WatchlistPlate).where(
                    WatchlistPlate.plate_text == plate_text,
                    WatchlistPlate.is_active == True,  # noqa: E712
                )
                watchlist_entry = await db.scalar(stmt)
                is_watchlist = watchlist_entry is not None

                if is_watchlist:
                    watchlist_hit = True
                    matched_name = plate_text

                rec = PlateRecognition(
                    event_id=event_id,
                    plate_text=plate_text,
                    confidence=plate_info.get("confidence"),
                    is_watchlist=is_watchlist,
                )
                db.add(rec)

                if is_watchlist:
                    logger.warning(
                        "WATCHLIST PLATE — {} detected on camera {} (category: {})",
                        plate_text,
                        camera,
                        watchlist_entry.category,
                    )

        await db.commit()
        db_id = event.id

    # Push to SSE clients (dashboard real-time feed)
    await push_event({
        "db_id": db_id,
        "event_id": event_id,
        "camera": camera,
        "label": label,
        "detected_at": datetime.now(timezone.utc).isoformat(),
        "has_snapshot": has_snapshot,
        "watchlist_hit": watchlist_hit,
        "matched_name": matched_name,
    })

    # Clean up temp snapshot file
    if snapshot_path:
        Path(snapshot_path).unlink(missing_ok=True)


def _on_message(client: mqtt.Client, userdata, message: mqtt.MQTTMessage) -> None:
    """MQTT callback on incoming message — dispatch async handler to the event loop."""
    try:
        payload = json.loads(message.payload.decode("utf-8"))
    except json.JSONDecodeError:
        logger.warning("Invalid JSON in MQTT payload: {}", message.payload[:200])
        return

    loop: asyncio.AbstractEventLoop = userdata["loop"]
    asyncio.run_coroutine_threadsafe(_handle_event(payload), loop)


def _on_connect(client: mqtt.Client, userdata, flags, rc, properties=None) -> None:
    if rc == 0:
        logger.info("Connected to MQTT broker {}:{}", settings.mqtt_host, settings.mqtt_port)
        client.subscribe(settings.mqtt_topic_events, qos=1)
        logger.info("Subscribed to topic: {}", settings.mqtt_topic_events)
    else:
        logger.error("Failed to connect to MQTT, code: {}", rc)


def _on_disconnect(client: mqtt.Client, userdata, disconnect_flags, rc, properties=None) -> None:
    logger.warning("Disconnected from MQTT broker (rc={}). Auto-reconnecting...", rc)


def create_mqtt_client(loop: asyncio.AbstractEventLoop) -> mqtt.Client:
    client = mqtt.Client(
        mqtt.CallbackAPIVersion.VERSION2,
        client_id="cctv_worker",
        userdata={"loop": loop},
    )
    client.on_connect = _on_connect
    client.on_message = _on_message
    client.on_disconnect = _on_disconnect

    client.connect(settings.mqtt_host, settings.mqtt_port, keepalive=60)
    client.loop_start()
    return client
