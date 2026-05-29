#!/usr/bin/env python3
"""
CLI for enrolling faces into the watchlist system.

Usage:
  python enroll_face.py --photo /path/photo.jpg --name "John Doe" \
      --nik 3201234567890001 --category blacklist --notes "Wanted for fraud"

  python enroll_face.py --list      # List all enrolled faces
  python enroll_face.py --delete 5  # Delete person with ID 5
"""
import argparse
import sys
from pathlib import Path

# Ensure api/ is importable
sys.path.insert(0, str(Path(__file__).parent.parent / "api"))

import cv2
import asyncpg
import asyncio
from loguru import logger

from config import settings
from pipelines.face import enroll_face, delete_face, _get_qdrant, _ensure_collection


async def _get_pg():
    url = settings.postgres_url.replace("postgresql+asyncpg://", "postgresql://")
    return await asyncpg.connect(url)


async def cmd_enroll(args):
    photo_path = Path(args.photo)
    if not photo_path.exists():
        logger.error("Photo file not found: {}", photo_path)
        sys.exit(1)

    image = cv2.imread(str(photo_path))
    if image is None:
        logger.error("Cannot read photo file: {}", photo_path)
        sys.exit(1)

    # Save to PostgreSQL first
    conn = await _get_pg()
    try:
        row = await conn.fetchrow(
            """
            INSERT INTO watchlist_persons (name, nik, category, notes, photo_path, enrolled_by)
            VALUES ($1, $2, $3, $4, $5, $6)
            RETURNING id
            """,
            args.name,
            args.nik,
            args.category,
            args.notes,
            str(photo_path.resolve()),
            "cli_script",
        )
        person_id = row["id"]

        qdrant_id = enroll_face(
            image=image,
            person_id=person_id,
            name=args.name,
            category=args.category,
            extra={"nik": args.nik},
        )

        if qdrant_id is None:
            await conn.execute("DELETE FROM watchlist_persons WHERE id = $1", person_id)
            logger.error("No face detected in photo. Make sure the photo is clear, well-lit, and front-facing.")
            sys.exit(1)

        await conn.execute(
            "UPDATE watchlist_persons SET qdrant_id = $1 WHERE id = $2",
            qdrant_id,
            person_id,
        )
        logger.success(
            "Enrolled: {} (ID: {}, Qdrant: {}, category: {})",
            args.name, person_id, qdrant_id, args.category
        )
    finally:
        await conn.close()


async def cmd_list(args):
    conn = await _get_pg()
    try:
        rows = await conn.fetch(
            "SELECT id, name, nik, category, enrolled_at FROM watchlist_persons WHERE is_active = TRUE ORDER BY id"
        )
        if not rows:
            print("No enrolled faces.")
            return
        print(f"\n{'ID':<5} {'Name':<30} {'NIK':<20} {'Category':<15} {'Enrolled'}")
        print("-" * 90)
        for r in rows:
            print(f"{r['id']:<5} {r['name']:<30} {(r['nik'] or '-'):<20} {r['category']:<15} {r['enrolled_at'].strftime('%d-%m-%Y %H:%M')}")
    finally:
        await conn.close()


async def cmd_delete(args):
    conn = await _get_pg()
    try:
        row = await conn.fetchrow(
            "SELECT id, name, qdrant_id FROM watchlist_persons WHERE id = $1 AND is_active = TRUE",
            args.delete,
        )
        if not row:
            logger.error("Person ID {} not found or already deleted.", args.delete)
            sys.exit(1)

        if row["qdrant_id"]:
            delete_face(row["qdrant_id"])

        await conn.execute(
            "UPDATE watchlist_persons SET is_active = FALSE WHERE id = $1",
            args.delete,
        )
        logger.success("Person {} ({}) removed from watchlist.", row["name"], args.delete)
    finally:
        await conn.close()


def main():
    parser = argparse.ArgumentParser(description="Enroll/manage faces in the CCTV watchlist")
    parser.add_argument("--photo", help="Path to face photo (JPG/PNG)")
    parser.add_argument("--name", help="Person's full name")
    parser.add_argument("--nik", help="National ID number (optional)", default=None)
    parser.add_argument("--category", choices=["blacklist", "whitelist", "vip", "staff"], default="blacklist")
    parser.add_argument("--notes", help="Additional notes", default=None)
    parser.add_argument("--list", action="store_true", help="List all enrolled faces")
    parser.add_argument("--delete", type=int, metavar="ID", help="Delete person by ID")
    args = parser.parse_args()

    if args.list:
        asyncio.run(cmd_list(args))
    elif args.delete:
        asyncio.run(cmd_delete(args))
    elif args.photo and args.name:
        asyncio.run(cmd_enroll(args))
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
