import shutil
from pathlib import Path
from typing import Annotated

import cv2
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from database import get_db
from models.events import WatchlistPerson, WatchlistPlate
from pipelines.face import enroll_face, delete_face

router = APIRouter(prefix="/watchlist", tags=["watchlist"])


# ─────────────────────────────────────────────
# Face Watchlist
# ─────────────────────────────────────────────

@router.get("/persons")
async def list_persons(db: Annotated[AsyncSession, Depends(get_db)]):
    result = await db.execute(select(WatchlistPerson).where(WatchlistPerson.is_active == True))  # noqa: E712
    persons = result.scalars().all()
    return [
        {
            "id": p.id,
            "name": p.name,
            "nik": p.nik,
            "category": p.category,
            "notes": p.notes,
            "enrolled_at": p.enrolled_at,
        }
        for p in persons
    ]


@router.post("/persons")
async def enroll_person(
    db: Annotated[AsyncSession, Depends(get_db)],
    photo: UploadFile = File(...),
    name: str = Form(...),
    nik: str = Form(None),
    category: str = Form("blacklist"),
    notes: str = Form(None),
    enrolled_by: str = Form(None),
):
    """Enroll a new face into the watchlist (Qdrant + PostgreSQL)."""
    photos_dir = Path(settings.ml_models_dir).parent / "photos"
    photos_dir.mkdir(exist_ok=True)

    # Save photo
    safe_name = name.replace(" ", "_").lower()
    photo_path = photos_dir / f"{safe_name}_{photo.filename}"
    with photo_path.open("wb") as f:
        shutil.copyfileobj(photo.file, f)

    # Read image
    image = cv2.imread(str(photo_path))
    if image is None:
        raise HTTPException(status_code=400, detail="Invalid photo file")

    # Save to DB first to get person_id
    person = WatchlistPerson(
        name=name,
        nik=nik,
        category=category,
        notes=notes,
        photo_path=str(photo_path),
        enrolled_by=enrolled_by,
    )
    db.add(person)
    await db.flush()

    # Enroll into Qdrant
    qdrant_id = enroll_face(
        image=image,
        person_id=person.id,
        name=name,
        category=category,
        extra={"nik": nik},
    )

    if qdrant_id is None:
        await db.rollback()
        photo_path.unlink(missing_ok=True)
        raise HTTPException(status_code=422, detail="No face detected in photo. Please use a clear, front-facing photo.")

    person.qdrant_id = qdrant_id
    await db.commit()

    return {"id": person.id, "name": name, "qdrant_id": qdrant_id, "message": "Successfully enrolled"}


@router.delete("/persons/{person_id}")
async def remove_person(person_id: int, db: Annotated[AsyncSession, Depends(get_db)]):
    person = await db.get(WatchlistPerson, person_id)
    if not person:
        raise HTTPException(status_code=404, detail="Person not found")

    if person.qdrant_id:
        delete_face(person.qdrant_id)

    person.is_active = False
    await db.commit()
    return {"message": f"Person {person.name} removed from watchlist"}


# ─────────────────────────────────────────────
# Plate Watchlist
# ─────────────────────────────────────────────

class PlateCreate(BaseModel):
    plate_text: str
    category: str = "blacklist"
    notes: str | None = None


@router.get("/plates")
async def list_plates(db: Annotated[AsyncSession, Depends(get_db)]):
    result = await db.execute(select(WatchlistPlate).where(WatchlistPlate.is_active == True))  # noqa: E712
    return [{"id": p.id, "plate": p.plate_text, "category": p.category, "notes": p.notes} for p in result.scalars()]


@router.post("/plates")
async def add_plate(payload: PlateCreate, db: Annotated[AsyncSession, Depends(get_db)]):
    plate_text = payload.plate_text.upper().strip()
    existing = await db.scalar(select(WatchlistPlate).where(WatchlistPlate.plate_text == plate_text))
    if existing:
        raise HTTPException(status_code=409, detail="Plate already exists in watchlist")

    plate = WatchlistPlate(plate_text=plate_text, category=payload.category, notes=payload.notes)
    db.add(plate)
    await db.commit()
    return {"id": plate.id, "plate": plate_text, "message": "Plate added to watchlist"}


@router.delete("/plates/{plate_id}")
async def remove_plate(plate_id: int, db: Annotated[AsyncSession, Depends(get_db)]):
    plate = await db.get(WatchlistPlate, plate_id)
    if not plate:
        raise HTTPException(status_code=404, detail="Plate not found")
    plate.is_active = False
    await db.commit()
    return {"message": f"Plate {plate.plate_text} removed from watchlist"}
