from datetime import datetime, timezone

from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession

from models.events import PeopleCount


async def process_zone_count_event(payload: dict, db: AsyncSession) -> dict:
    """
    Process a zone occupancy event from Frigate via MQTT.
    Frigate topic: frigate/{camera}/zone/{zone_name}
    Payload contains the number of objects detected in the zone.
    """
    camera = payload.get("camera", "unknown")
    zone = payload.get("zone", "unknown")
    count = payload.get("count", 0)
    event_type = payload.get("type", "person")

    if event_type != "person":
        return {"skipped": True, "reason": "not a person event"}

    record = PeopleCount(
        camera=camera,
        zone=zone,
        count=count,
        counted_at=datetime.now(timezone.utc),
    )
    db.add(record)
    await db.commit()

    logger.info("People count update — camera: {}, zone: {}, count: {}", camera, zone, count)
    return {"camera": camera, "zone": zone, "count": count}


def parse_frigate_stats_for_counts(stats_payload: dict) -> list[dict]:
    """
    Parse the Frigate stats topic (frigate/stats) to get
    object counts per zone across all cameras.
    """
    results = []
    cameras = stats_payload.get("cameras", {})
    for cam_name, cam_data in cameras.items():
        detection_fps = cam_data.get("detection_fps", 0)
        # Frigate stats do not directly include zone counts —
        # zone counts come from the frigate/{camera}/zone/{zone} topic.
        # This is a placeholder for future expansion.
        results.append({
            "camera": cam_name,
            "detection_fps": detection_fps,
        })
    return results
