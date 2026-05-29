#!/usr/bin/env python3
"""
AI pipeline performance benchmark.

Usage:
  python benchmark.py --face /path/photo.jpg         # Test face recognition latency
  python benchmark.py --plate /path/plate_photo.jpg  # Test ALPR latency

Output: per-inference latency, throughput (fps), GPU memory usage
"""
import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "api"))

import cv2
import numpy as np
from loguru import logger


def benchmark_face(image_path: str, iterations: int = 10):
    from pipelines.face import _get_face_app, extract_embeddings, search_face

    logger.info("=== Benchmark Face Recognition Pipeline ===")
    _get_face_app()  # warm up

    image = cv2.imread(image_path)
    if image is None:
        logger.error("Cannot read image: {}", image_path)
        return

    # Benchmark embedding extraction
    times = []
    for i in range(iterations):
        t0 = time.perf_counter()
        embeddings = extract_embeddings(image)
        t1 = time.perf_counter()
        times.append(t1 - t0)
        logger.debug("Iter {}: {:.0f}ms, {} face(s) detected", i + 1, (t1 - t0) * 1000, len(embeddings))

    avg_ms = sum(times) / len(times) * 1000
    logger.info("Face embedding — avg: {:.1f}ms, min: {:.1f}ms, max: {:.1f}ms",
                avg_ms, min(times) * 1000, max(times) * 1000)

    if embeddings:
        # Benchmark Qdrant search
        times_search = []
        for _ in range(iterations):
            t0 = time.perf_counter()
            search_face(embeddings[0])
            t1 = time.perf_counter()
            times_search.append(t1 - t0)
        avg_search = sum(times_search) / len(times_search) * 1000
        logger.info("Qdrant search — avg: {:.1f}ms", avg_search)
        logger.info("Total face pipeline — avg: {:.1f}ms ({:.1f} fps)",
                    avg_ms + avg_search, 1000 / (avg_ms + avg_search))


def benchmark_alpr(image_path: str, iterations: int = 10):
    logger.info("=== Benchmark ALPR Pipeline ===")

    import asyncio
    from pipelines.alpr import process_vehicle_event

    # Warm up
    asyncio.run(process_vehicle_event(image_path))

    times = []
    for i in range(iterations):
        t0 = time.perf_counter()
        result = asyncio.run(process_vehicle_event(image_path))
        t1 = time.perf_counter()
        times.append(t1 - t0)
        plates = result.get("plates", [])
        logger.debug("Iter {}: {:.0f}ms, plates: {}", i + 1, (t1 - t0) * 1000,
                     [p["plate"] for p in plates])

    avg_ms = sum(times) / len(times) * 1000
    logger.info("ALPR pipeline — avg: {:.1f}ms, min: {:.1f}ms, max: {:.1f}ms ({:.1f} fps)",
                avg_ms, min(times) * 1000, max(times) * 1000, 1000 / avg_ms)


def gpu_memory_info():
    try:
        import subprocess
        result = subprocess.run(
            ["nvidia-smi", "--query-gpu=memory.used,memory.total,utilization.gpu",
             "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=5,
        )
        if result.returncode == 0:
            used, total, util = result.stdout.strip().split(", ")
            logger.info("GPU — memory: {}/{} MB, utilization: {}%", used, total, util)
    except Exception:
        logger.warning("nvidia-smi not available")


def main():
    parser = argparse.ArgumentParser(description="Benchmark CCTV AI pipelines")
    parser.add_argument("--face", metavar="IMAGE", help="Test face recognition")
    parser.add_argument("--plate", metavar="IMAGE", help="Test ALPR pipeline")
    parser.add_argument("-n", "--iterations", type=int, default=10)
    args = parser.parse_args()

    if not args.face and not args.plate:
        parser.print_help()
        sys.exit(1)

    gpu_memory_info()

    if args.face:
        benchmark_face(args.face, args.iterations)
        gpu_memory_info()

    if args.plate:
        benchmark_alpr(args.plate, args.iterations)
        gpu_memory_info()


if __name__ == "__main__":
    main()
