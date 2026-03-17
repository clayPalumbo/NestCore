"""FastAPI application — HTTP endpoints and WebSocket server bootstrap."""

from __future__ import annotations

import asyncio
import base64
import logging
import sys
from contextlib import asynccontextmanager
from pathlib import Path

import websockets
from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.responses import JSONResponse
from pydantic import BaseModel

# Ensure project root is on sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from shared.config import load_server_config
from server.providers.stt_faster_whisper import FasterWhisperSTT
from server.providers.tts_piper import PiperTTS
from server.routers.intent_router import IntentRouter
from server.adapters.homeassistant import HomeAssistantAdapter
from server.adapters.openclaw import OpenClawAdapter
from server.pipeline import VoicePipeline
from server.session import SessionManager

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Global state (initialised in lifespan)
# ---------------------------------------------------------------------------
_pipeline: VoicePipeline | None = None
_session_mgr: SessionManager | None = None
_ws_server = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _pipeline, _session_mgr, _ws_server

    cfg = load_server_config()
    logging.basicConfig(level=getattr(logging, cfg.log_level.upper(), logging.INFO))

    # Build providers
    stt = FasterWhisperSTT(cfg.stt)
    tts = PiperTTS(cfg.tts)
    router = IntentRouter(cfg.router)
    ha = HomeAssistantAdapter(cfg.homeassistant)
    oc = OpenClawAdapter(cfg.openclaw)

    # Startup
    await stt.startup()
    await tts.startup()
    await ha.startup()
    await oc.startup()

    _pipeline = VoicePipeline(stt=stt, tts=tts, router=router, ha=ha, openclaw=oc)
    _session_mgr = SessionManager(_pipeline)

    # Start WebSocket server alongside FastAPI
    _ws_server = await websockets.serve(
        _session_mgr.handle_connection,
        cfg.transport.host,
        cfg.transport.port,
        ping_interval=cfg.transport.ping_interval,
        ping_timeout=cfg.transport.ping_timeout,
        max_size=10 * 1024 * 1024,  # 10 MB max message
    )
    logger.info("WebSocket server listening on ws://%s:%d/v1/stream", cfg.transport.host, cfg.transport.port)

    yield

    # Shutdown
    if _ws_server:
        _ws_server.close()
        await _ws_server.wait_closed()
    await oc.shutdown()
    await ha.shutdown()
    await tts.shutdown()
    await stt.shutdown()


app = FastAPI(
    title="Voice Satellite Server",
    version="0.1.0",
    lifespan=lifespan,
)


# ---------------------------------------------------------------------------
# HTTP endpoints
# ---------------------------------------------------------------------------

@app.get("/health")
async def health():
    return {"status": "ok", "service": "voice-satellite-server"}


@app.get("/metrics")
async def metrics():
    if _session_mgr:
        return _session_mgr.metrics
    return {"active_connections": 0}


class AudioRequest(BaseModel):
    audio_b64: str  # base64-encoded PCM 16-bit 16kHz mono
    satellite_id: str = "http-client"
    room: str = "unknown"


@app.post("/v1/audio/request")
async def audio_request(req: AudioRequest):
    """Simple request/response endpoint — send audio, get text + audio back."""
    if not _pipeline:
        raise HTTPException(status_code=503, detail="Pipeline not ready")

    try:
        audio_bytes = base64.b64decode(req.audio_b64)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid base64 audio")

    result = await _pipeline.process_audio(audio_bytes, req.satellite_id, req.room)
    return JSONResponse(result)


@app.post("/v1/audio/upload")
async def audio_upload(
    file: UploadFile = File(...),
    satellite_id: str = "http-client",
    room: str = "unknown",
):
    """Upload a WAV/PCM file for processing."""
    if not _pipeline:
        raise HTTPException(status_code=503, detail="Pipeline not ready")

    audio_bytes = await file.read()
    result = await _pipeline.process_audio(audio_bytes, satellite_id, room)
    return JSONResponse(result)
