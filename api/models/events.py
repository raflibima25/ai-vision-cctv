from datetime import datetime
from sqlalchemy import BigInteger, Boolean, Float, ForeignKey, String, Text, DateTime, Integer
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database import Base


class DetectionEvent(Base):
    __tablename__ = "detection_events"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    event_id: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    camera: Mapped[str] = mapped_column(String(100), nullable=False)
    event_type: Mapped[str] = mapped_column(String(20), nullable=False)
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    snapshot_path: Mapped[str | None] = mapped_column(Text)
    extra: Mapped[dict] = mapped_column(JSONB, default=dict)

    face_results: Mapped[list["FaceRecognition"]] = relationship(back_populates="event")
    plate_results: Mapped[list["PlateRecognition"]] = relationship(back_populates="event")


class FaceRecognition(Base):
    __tablename__ = "face_recognitions"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    event_id: Mapped[str] = mapped_column(ForeignKey("detection_events.event_id"))
    matched_person_id: Mapped[int | None] = mapped_column(BigInteger)
    confidence: Mapped[float | None] = mapped_column(Float)
    is_watchlist: Mapped[bool] = mapped_column(Boolean, default=False)
    recognized_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)

    event: Mapped["DetectionEvent"] = relationship(back_populates="face_results")


class PlateRecognition(Base):
    __tablename__ = "plate_recognitions"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    event_id: Mapped[str] = mapped_column(ForeignKey("detection_events.event_id"))
    plate_text: Mapped[str | None] = mapped_column(String(20))
    confidence: Mapped[float | None] = mapped_column(Float)
    is_watchlist: Mapped[bool] = mapped_column(Boolean, default=False)
    recognized_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)

    event: Mapped["DetectionEvent"] = relationship(back_populates="plate_results")


class WatchlistPerson(Base):
    __tablename__ = "watchlist_persons"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    nik: Mapped[str | None] = mapped_column(String(20))
    category: Mapped[str] = mapped_column(String(50), default="blacklist")
    notes: Mapped[str | None] = mapped_column(Text)
    qdrant_id: Mapped[str | None] = mapped_column(String(36), unique=True)
    photo_path: Mapped[str | None] = mapped_column(Text)
    enrolled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    enrolled_by: Mapped[str | None] = mapped_column(String(100))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class WatchlistPlate(Base):
    __tablename__ = "watchlist_plates"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    plate_text: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    category: Mapped[str] = mapped_column(String(50), default="blacklist")
    notes: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)


class PeopleCount(Base):
    __tablename__ = "people_counts"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    camera: Mapped[str] = mapped_column(String(100), nullable=False)
    zone: Mapped[str] = mapped_column(String(100), nullable=False)
    count: Mapped[int] = mapped_column(Integer, default=0)
    counted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
