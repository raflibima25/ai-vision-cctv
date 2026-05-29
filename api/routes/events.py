from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import and_, desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from models.events import DetectionEvent, FaceRecognition, PlateRecognition
from sse_manager import subscribe

router = APIRouter(prefix="/events", tags=["events"])


@router.get("/stream")
async def event_stream():
    """SSE stream — real-time event feed untuk dashboard."""
    return StreamingResponse(
        subscribe(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Access-Control-Allow-Origin": "*",
        },
    )


@router.get("/")
async def list_events(
    db: Annotated[AsyncSession, Depends(get_db)],
    camera: str | None = Query(None),
    event_type: str | None = Query(None),
    limit: int = Query(50, le=500),
    offset: int = Query(0),
):
    """Ambil history event dengan filter opsional."""
    stmt = select(DetectionEvent).order_by(desc(DetectionEvent.detected_at)).limit(limit).offset(offset)

    if camera:
        stmt = stmt.where(DetectionEvent.camera == camera)
    if event_type:
        stmt = stmt.where(DetectionEvent.event_type == event_type)

    result = await db.execute(stmt)
    events = result.scalars().all()
    return [
        {
            "id": e.id,
            "event_id": e.event_id,
            "camera": e.camera,
            "type": e.event_type,
            "detected_at": e.detected_at,
            "snapshot_path": e.snapshot_path,
        }
        for e in events
    ]


@router.get("/analytics/summary")
async def analytics_summary(db: Annotated[AsyncSession, Depends(get_db)]):
    """Ringkasan statistik 24 jam terakhir untuk dashboard."""
    since = datetime.now(timezone.utc) - timedelta(hours=24)

    total = await db.scalar(
        select(func.count()).select_from(DetectionEvent)
        .where(DetectionEvent.detected_at >= since)
    ) or 0

    by_type_result = await db.execute(
        select(DetectionEvent.event_type, func.count())
        .where(DetectionEvent.detected_at >= since)
        .group_by(DetectionEvent.event_type)
    )
    by_type = {row[0]: row[1] for row in by_type_result}

    face_alerts = await db.scalar(
        select(func.count()).select_from(FaceRecognition)
        .where(and_(FaceRecognition.is_watchlist == True, FaceRecognition.recognized_at >= since))  # noqa: E712
    ) or 0

    plate_alerts = await db.scalar(
        select(func.count()).select_from(PlateRecognition)
        .where(and_(PlateRecognition.is_watchlist == True, PlateRecognition.recognized_at >= since))  # noqa: E712
    ) or 0

    hourly_result = await db.execute(
        select(
            func.date_trunc("hour", DetectionEvent.detected_at).label("hour"),
            func.count().label("count"),
        )
        .where(DetectionEvent.detected_at >= since)
        .group_by("hour")
        .order_by("hour")
    )
    hourly = [{"hour": row.hour.isoformat(), "count": row.count} for row in hourly_result]

    return {
        "total_24h": total,
        "by_type": by_type,
        "face_alerts": face_alerts,
        "plate_alerts": plate_alerts,
        "hourly": hourly,
    }


@router.get("/plates/search")
async def search_plates(
    db: Annotated[AsyncSession, Depends(get_db)],
    q: str = Query(..., min_length=2),
    from_date: datetime | None = Query(None),
    to_date: datetime | None = Query(None),
):
    """Cari plat nomor di history."""
    stmt = (
        select(PlateRecognition, DetectionEvent)
        .join(DetectionEvent, DetectionEvent.event_id == PlateRecognition.event_id)
        .where(PlateRecognition.plate_text.ilike(f"%{q}%"))
        .order_by(desc(PlateRecognition.recognized_at))
        .limit(100)
    )
    if from_date:
        stmt = stmt.where(PlateRecognition.recognized_at >= from_date)
    if to_date:
        stmt = stmt.where(PlateRecognition.recognized_at <= to_date)

    result = await db.execute(stmt)
    rows = result.all()
    return [
        {
            "plate": r.PlateRecognition.plate_text,
            "confidence": r.PlateRecognition.confidence,
            "is_watchlist": r.PlateRecognition.is_watchlist,
            "camera": r.DetectionEvent.camera,
            "recognized_at": r.PlateRecognition.recognized_at,
            "event_id": r.DetectionEvent.event_id,
        }
        for r in rows
    ]


@router.get("/faces/watchlist-matches")
async def watchlist_face_matches(
    db: Annotated[AsyncSession, Depends(get_db)],
    limit: int = Query(20, le=200),
):
    """Ambil event face recognition yang match watchlist."""
    stmt = (
        select(FaceRecognition, DetectionEvent)
        .join(DetectionEvent, DetectionEvent.event_id == FaceRecognition.event_id)
        .where(FaceRecognition.is_watchlist == True)  # noqa: E712
        .order_by(desc(FaceRecognition.recognized_at))
        .limit(limit)
    )
    result = await db.execute(stmt)
    return [
        {
            "person_id": r.FaceRecognition.matched_person_id,
            "confidence": r.FaceRecognition.confidence,
            "camera": r.DetectionEvent.camera,
            "recognized_at": r.FaceRecognition.recognized_at,
            "event_id": r.DetectionEvent.event_id,
        }
        for r in result.all()
    ]
