# main.py
import asyncio
import fractions
import av
import cv2
import mysql.connector
import os
from fastapi import APIRouter
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from datetime import datetime
from aiortc import (
    RTCPeerConnection,
    RTCSessionDescription,
    RTCConfiguration,
    RTCIceServer,
)
from aiortc.contrib.media import MediaStreamTrack

from engine import Engine
router = APIRouter()
app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

engine = Engine(
    model_path=r"C:\Users\vijay\Downloads\f-s-detection.pt",
    video_path=r"C:\Users\vijay\Downloads\video 1.mp4",
)

pcs = set()

def get_db():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        database=os.getenv("DB_NAME"),
    )


# -------------------------
@app.on_event("startup")
async def startup():
    print("🚀 Server ready")

# -------------------------
@app.get("/start")
def start():
    if engine.is_running():
        return {"message": "Already running"}

    engine.start()
    engine.wait_for_frame(5)

    return {"message": "Detection started"}

# -------------------------
@app.post("/stop")
def stop():
    engine.stop()
    return {"message": "Stopped"}

# -------------------------
@app.get("/status")
def status():
    return engine.get_status()

# =====================================================
class EngineVideoTrack(MediaStreamTrack):
    kind = "video"

    def __init__(self, engine: Engine):
        super().__init__()
        self.engine = engine
        self.pts = 0
        self.time_base = fractions.Fraction(1, 30)

    async def recv(self):
        while self.engine.latest_frame is None:
            await asyncio.sleep(0.01)

        frame = self.engine.latest_frame.copy()
        frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

        video = av.VideoFrame.from_ndarray(frame, format="rgb24")
        video.pts = self.pts
        video.time_base = self.time_base
        self.pts += 1

        return video

# =====================================================
@app.post("/webrtc/offer")
async def webrtc_offer(request: Request):
    params = await request.json()

    offer = RTCSessionDescription(
        sdp=params["sdp"],
        type=params["type"],
    )

    print("📡 WebRTC offer received")

    pc = RTCPeerConnection(
        RTCConfiguration(
            iceServers=[
                RTCIceServer(urls=["stun:stun.l.google.com:19302"])
            ]
        )
    )

    pcs.add(pc)

    await pc.setRemoteDescription(offer)
    pc.addTrack(EngineVideoTrack(engine))

    answer = await pc.createAnswer()
    await pc.setLocalDescription(answer)

    return {
        "sdp": pc.localDescription.sdp,
        "type": pc.localDescription.type,
    }

# -------------------------
@app.get("/history")
def history():
    db = mysql.connector.connect(
        host=os.getenv("DB_HOST"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        database=os.getenv("DB_NAME"),
    )

    cursor = db.cursor(dictionary=True)

    cursor.execute(
        """
        SELECT
            date,
            `from`,
            `to`,
            anamoly_type
        FROM anamoly_detection
        WHERE project_id = %s
        ORDER BY created_at DESC
        LIMIT 50
        """,
        ("fire-smoke-detection",),
    )

    rows = cursor.fetchall()
    cursor.close()
    db.close()

    episodes = []

    for r in rows:
        start = r["from"]
        end = r["to"]

        duration = int((end - start).total_seconds())

        episodes.append({
            "date": r["date"].strftime("%Y-%m-%d"),
            "from": start.strftime("%H:%M:%S"),
            "to": end.strftime("%H:%M:%S"),
            "duration": f"{duration}s",
            "detected_class": r["anamoly_type"].title(),
            "action": "Alarm",
        })

    return episodes