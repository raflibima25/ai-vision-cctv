import uuid
from pathlib import Path

import cv2
import numpy as np
from insightface.app import FaceAnalysis
from loguru import logger
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams

from config import settings

_app: FaceAnalysis | None = None
_qdrant: QdrantClient | None = None
EMBEDDING_DIM = 512  # buffalo_l produces 512-dimensional embeddings


def _get_face_app() -> FaceAnalysis:
    global _app
    if _app is None:
        _app = FaceAnalysis(
            name=settings.insightface_model,
            root=settings.ml_models_dir,
            providers=["CUDAExecutionProvider", "CPUExecutionProvider"],
        )
        _app.prepare(ctx_id=0, det_size=(640, 640))
        logger.info("InsightFace model loaded: {}", settings.insightface_model)
    return _app


def _get_qdrant() -> QdrantClient:
    global _qdrant
    if _qdrant is None:
        _qdrant = QdrantClient(host=settings.qdrant_host, port=settings.qdrant_port)
        _ensure_collection(_qdrant)
    return _qdrant


def _ensure_collection(client: QdrantClient) -> None:
    existing = [c.name for c in client.get_collections().collections]
    if settings.qdrant_collection_faces not in existing:
        client.create_collection(
            collection_name=settings.qdrant_collection_faces,
            vectors_config=VectorParams(size=EMBEDDING_DIM, distance=Distance.COSINE),
        )
        logger.info("Qdrant collection '{}' created", settings.qdrant_collection_faces)


def extract_embeddings(image: np.ndarray) -> list[np.ndarray]:
    """Extract face embeddings from an image. Returns a list (may contain > 1 face)."""
    app = _get_face_app()
    faces = app.get(image)
    return [face.normed_embedding for face in faces]


def search_face(embedding: np.ndarray, top_k: int = 1) -> list[dict]:
    """Search for similar faces in Qdrant. Returns a list of results with score & payload."""
    client = _get_qdrant()
    results = client.search(
        collection_name=settings.qdrant_collection_faces,
        query_vector=embedding.tolist(),
        limit=top_k,
        with_payload=True,
    )
    return [
        {
            "qdrant_id": str(r.id),
            "score": r.score,
            "payload": r.payload,
            "is_match": r.score >= settings.face_match_threshold,
        }
        for r in results
    ]


def enroll_face(image: np.ndarray, person_id: int, name: str, category: str, extra: dict | None = None) -> str | None:
    """
    Enroll a face into Qdrant.
    Returns the qdrant_id (UUID) on success, or None if no face is detected.
    """
    embeddings = extract_embeddings(image)
    if not embeddings:
        logger.warning("No face detected during enroll for person_id={}", person_id)
        return None

    if len(embeddings) > 1:
        logger.warning("More than 1 face detected — using the first (largest) face")

    embedding = embeddings[0]
    qdrant_id = str(uuid.uuid4())

    client = _get_qdrant()
    client.upsert(
        collection_name=settings.qdrant_collection_faces,
        points=[
            PointStruct(
                id=qdrant_id,
                vector=embedding.tolist(),
                payload={
                    "person_id": person_id,
                    "name": name,
                    "category": category,
                    **(extra or {}),
                },
            )
        ],
    )
    logger.info("Face {} (id={}) enrolled to Qdrant with id={}", name, person_id, qdrant_id)
    return qdrant_id


def delete_face(qdrant_id: str) -> None:
    """Delete a face embedding from Qdrant."""
    client = _get_qdrant()
    client.delete(
        collection_name=settings.qdrant_collection_faces,
        points_selector=[qdrant_id],
    )


async def process_person_event(snapshot_path: str) -> dict:
    """
    Main pipeline: receives a snapshot path from a Frigate event,
    runs face recognition, and returns the result.
    """
    path = Path(snapshot_path)
    if not path.exists():
        logger.error("Snapshot not found: {}", snapshot_path)
        return {"error": "snapshot_not_found", "faces": []}

    image = cv2.imread(str(path))
    if image is None:
        return {"error": "cannot_read_image", "faces": []}

    embeddings = extract_embeddings(image)
    if not embeddings:
        return {"faces": [], "face_count": 0, "note": "no_face_detected"}

    results = []
    for emb in embeddings:
        matches = search_face(emb, top_k=1)
        best = matches[0] if matches else None
        results.append(
            {
                "matched": best["is_match"] if best else False,
                "score": best["score"] if best else 0.0,
                "person": best["payload"] if (best and best["is_match"]) else None,
                "qdrant_id": best["qdrant_id"] if best else None,
            }
        )

    return {"faces": results, "face_count": len(embeddings)}
