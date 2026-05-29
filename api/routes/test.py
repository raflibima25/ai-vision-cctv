"""
Test endpoints for direct AI pipeline verification without waiting for a camera event.
For debugging and POC use only — remove in production.
"""
import cv2
import numpy as np
from fastapi import APIRouter, File, HTTPException, UploadFile

from pipelines.alpr import run_alpr_on_image
from pipelines.face import extract_embeddings, search_face

router = APIRouter(prefix="/test", tags=["test (POC only)"])


@router.post("/alpr")
async def test_alpr(image: UploadFile = File(...)):
    """
    Upload a vehicle/license plate image → run ALPR pipeline directly.
    Use this to verify accuracy without needing the camera to detect a car.
    """
    contents = await image.read()
    arr = np.frombuffer(contents, np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None:
        raise HTTPException(status_code=400, detail="Invalid image")

    result = run_alpr_on_image(img)
    return result


@router.post("/face")
async def test_face(image: UploadFile = File(...)):
    """
    Upload a face photo → extract embedding + search Qdrant watchlist.
    Use this to verify face recognition accuracy without a camera.
    """
    contents = await image.read()
    arr = np.frombuffer(contents, np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None:
        raise HTTPException(status_code=400, detail="Invalid image")

    embeddings = extract_embeddings(img)
    if not embeddings:
        return {"face_count": 0, "note": "No face detected", "matches": []}

    matches = []
    for emb in embeddings:
        results = search_face(emb, top_k=3)
        matches.append(results)

    return {
        "face_count": len(embeddings),
        "matches": matches,
    }
