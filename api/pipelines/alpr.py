import re
from pathlib import Path

import cv2
import numpy as np
from loguru import logger

from config import settings

_alpr = None
_ocr = None


def _get_alpr():
    global _alpr
    if _alpr is None:
        try:
            from fast_alpr import ALPR
            _alpr = ALPR(
                detector_model="yolo-v9-t-640-license-plate-end2end",
                ocr_model="yolo-v9-t-640-license-plate-end2end",
            )
            logger.info("fast-alpr model loaded")
        except Exception as e:
            logger.warning("fast-alpr failed to load: {}. Falling back to EasyOCR.", e)
            _alpr = "fallback"
    return _alpr


def _get_ocr():
    """EasyOCR as fallback OCR — easier to install than PaddleOCR."""
    global _ocr
    if _ocr is None:
        import easyocr
        _ocr = easyocr.Reader(["en"], gpu=False)
        logger.info("EasyOCR loaded")
    return _ocr


def _normalize_plate(text: str) -> str:
    """Normalize license plate format (strip spaces, uppercase, alphanumeric only)."""
    text = text.upper().strip()
    text = re.sub(r"[^A-Z0-9]", "", text)
    return text


def _ocr_fallback(image: np.ndarray) -> list[dict]:
    """EasyOCR fallback: read text from the full image."""
    ocr = _get_ocr()
    results = ocr.readtext(image, detail=1)
    logger.debug("EasyOCR raw results ({} detections):", len(results))
    for (_, text, score) in results:
        normalized = _normalize_plate(text)
        logger.debug("  text='{}' normalized='{}' score={:.3f}", text, normalized, score)
    plates = []
    for (_, text, score) in results:
        normalized = _normalize_plate(text)
        # Heuristic filter: license plates are typically 4–12 alphanumeric characters
        if score >= settings.ocr_confidence_threshold and 4 <= len(normalized) <= 12:
            plates.append({"plate": normalized, "confidence": float(score), "method": "easyocr"})
    return plates


def run_alpr_on_image(image_bgr: np.ndarray) -> dict:
    """Run the ALPR pipeline directly on a numpy array (used by the test endpoint)."""
    logger.debug("run_alpr_on_image — shape={} dtype={}", image_bgr.shape, image_bgr.dtype)
    plates = []
    alpr = _get_alpr()
    if alpr != "fallback":
        try:
            alpr_results = alpr.run(image_bgr)
            logger.debug("fast-alpr raw results ({} detections):", len(alpr_results))
            for result in alpr_results:
                ocr_text = result.ocr.text if result.ocr else "—"
                ocr_conf = result.ocr.confidence if result.ocr else 0.0
                logger.debug("  plate='{}' confidence={:.3f} (threshold={})", ocr_text, ocr_conf, settings.alpr_confidence_threshold)
            for result in alpr_results:
                if result.ocr and result.ocr.confidence >= settings.alpr_confidence_threshold:
                    normalized = _normalize_plate(result.ocr.text)
                    if normalized:
                        plates.append({
                            "plate": normalized,
                            "confidence": float(result.ocr.confidence),
                            "method": "fast-alpr",
                        })
        except Exception as e:
            logger.warning("fast-alpr error: {}, falling back to EasyOCR", e)
            plates = _ocr_fallback(image_bgr)
    else:
        plates = _ocr_fallback(image_bgr)

    if not plates:
        plates = _ocr_fallback(image_bgr)

    logger.info("ALPR direct test — {} plate(s) found: {}", len(plates), [p["plate"] for p in plates])
    return {"plates": plates, "plate_count": len(plates)}


async def process_vehicle_event(snapshot_path: str) -> dict:
    """
    Main ALPR pipeline: receives a vehicle snapshot path from Frigate,
    extracts and reads the license plate, returns the result.
    """
    path = Path(snapshot_path)
    if not path.exists():
        logger.error("Snapshot not found: {}", snapshot_path)
        return {"error": "snapshot_not_found", "plates": []}

    image_bgr = cv2.imread(str(path))
    if image_bgr is None:
        return {"error": "cannot_read_image", "plates": []}

    plates = []

    alpr = _get_alpr()
    if alpr != "fallback":
        try:
            # fast-alpr expects BGR numpy array
            alpr_results = alpr.run(image_bgr)
            for result in alpr_results:
                if result.ocr and result.ocr.confidence >= settings.alpr_confidence_threshold:
                    normalized = _normalize_plate(result.ocr.text)
                    if normalized:
                        plates.append({
                            "plate": normalized,
                            "confidence": float(result.ocr.confidence),
                            "method": "fast-alpr",
                            "bbox": result.detection.bounding_box if result.detection else None,
                        })
        except Exception as e:
            logger.warning("fast-alpr error: {}, falling back to EasyOCR", e)
            plates = _ocr_fallback(image_bgr)
    else:
        plates = _ocr_fallback(image_bgr)

    if not plates:
        # EasyOCR fallback on the full image
        plates = _ocr_fallback(image_bgr)

    logger.debug("ALPR result for {}: {}", snapshot_path, plates)
    return {"plates": plates, "plate_count": len(plates)}
