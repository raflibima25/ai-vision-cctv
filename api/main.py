import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger

import sys

from config import settings
from mqtt_listener import create_mqtt_client
from routes import watchlist_router, events_router, test_router

logger.remove()
logger.add(sys.stderr, level="DEBUG")

_mqtt_client = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _mqtt_client
    logger.info("Starting CCTV AI Worker Service")

    loop = asyncio.get_event_loop()
    _mqtt_client = create_mqtt_client(loop)
    logger.info("MQTT listener started")

    yield

    if _mqtt_client:
        _mqtt_client.loop_stop()
        _mqtt_client.disconnect()
    logger.info("CCTV AI Worker Service stopped")


app = FastAPI(
    title="CCTV AI Vision API",
    description="Backend untuk sistem CCTV cerdas — face recognition, ALPR, people counting",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Restrict di production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(watchlist_router)
app.include_router(events_router)
app.include_router(test_router)


@app.get("/health")
async def health():
    return {"status": "ok", "service": "cctv-ai-worker"}
