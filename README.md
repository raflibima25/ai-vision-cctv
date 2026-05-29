# AI Vision CCTV — Immigration Agency

An open-source intelligent CCTV system for detection and recognition:
- **Face Recognition** — identify individuals against a watchlist database
- **ALPR (License Plate Recognition)** — read vehicle license plates
- **People Counting** — count persons per zone/area

---

## Architecture

```
Camera (RTSP / USB Webcam)
        │
        ▼
  Frigate NVR          ← lightweight object detection (YOLO), triggers events via MQTT
        │ MQTT event + snapshot
        ▼
  FastAPI Worker       ← specialized AI pipelines (face, ALPR, people count)
  ├── InsightFace      → face recognition + Qdrant vector search
  ├── fast-alpr        → license plate detection + EasyOCR
  └── Crowd counter    → from Frigate zone events
        │
        ▼
  PostgreSQL + Qdrant  ← event log, detection results, face embeddings
        │
        ▼
  Next.js Dashboard    ← live feed, events, watchlist management
```

**Stack:**

| Component | Technology |
|---|---|
| NVR | Frigate NVR (stable) |
| Object Detection | YOLOv8n via Frigate (CPU/GPU) |
| Face Recognition | InsightFace buffalo_l + Qdrant |
| License Plate | fast-alpr + EasyOCR |
| Database | PostgreSQL 16 (pgvector) |
| Vector DB | Qdrant |
| Message Broker | Mosquitto MQTT |
| Backend API | FastAPI (Python 3.11) |
| Dashboard | Next.js |

---

## Prerequisites

### Required software

| Software | Notes |
|---|---|
| [Docker Desktop](https://www.docker.com/products/docker-desktop/) | With WSL2 backend enabled |
| [FFmpeg](https://www.gyan.dev/ffmpeg/builds/) | Add to Windows PATH |
| [MediaMTX](https://github.com/bluenviron/mediamtx/releases) | RTSP server for USB webcam |
| Git | Optional |

### Hardware

- NVIDIA GPU (recommended for production; CPU is sufficient for POC)
- RTSP IP camera or USB webcam (Logitech C270, etc.)

---

## Setup: USB Webcam → RTSP Stream (Windows)

Frigate runs inside Docker and cannot directly access a Windows USB webcam. The solution is to use **MediaMTX** as an intermediary RTSP server.

### Step 1 — Start MediaMTX

1. Download `mediamtx_vX.X.X_windows_amd64.zip` from [GitHub Releases](https://github.com/bluenviron/mediamtx/releases)
2. Extract and double-click **`mediamtx.exe`**
3. Keep this terminal open (listening on port `8554`)

### Step 2 — Find your camera name

Run this script to list registered camera devices on Windows:

```
scripts\windows\list_cameras.bat
```

Example output:
```
"Logi C270 HD WebCam"
```

If your camera name differs, edit the `WEBCAM_NAME` variable in `scripts\windows\start_webcam_stream.bat`.

### Step 3 — Push webcam to MediaMTX

Double-click:
```
scripts\windows\start_webcam_stream.bat
```

This script automatically:
- Kills any `ffplay`/`ffmpeg` processes holding the camera
- Pushes the webcam stream to `rtsp://localhost:8554/webcam`
- Auto-reconnects on disconnect

Successful output:
```
frame= 230 fps= 15 q=21.0 size=N/A time=00:00:15.33 bitrate=N/A dup=0 drop=0 speed=1x
```

### Step 4 — Verify the stream (optional)

Open a new CMD window (keep the streaming window open), then:
```cmd
ffplay rtsp://localhost:8554/webcam
```
If the webcam image appears, the stream is confirmed.

---

## Setup: IP RTSP Camera (Optional)

Edit `frigate/config.yml`, uncomment and update the camera URL:

```yaml
cameras:
  entrance:
    ffmpeg:
      inputs:
        - path: rtsp://admin:password@192.168.1.100:554/stream1
```

---

## Environment Configuration

```bash
cp .env.example .env
```

Edit `.env`:

```env
# Frigate internal RTSP password (for re-streaming Frigate to other clients)
FRIGATE_RTSP_PASSWORD=change_to_a_secure_password

# PostgreSQL
POSTGRES_USER=cctv
POSTGRES_PASSWORD=change_to_a_secure_password
POSTGRES_DB=cctv_db

# Host port for PostgreSQL — change if it conflicts with PG12/PG16 already running
# PG12 typically uses 5432, PG16 typically uses 5433 → 5435 is safe
POSTGRES_HOST_PORT=5435

# MediaMTX port (default 8554, adjust if changed in mediamtx.exe)
MEDIAMTX_PORT=8554
```

> **PostgreSQL port note:** The API service inside Docker always connects to `postgres:5432` via the internal network. `POSTGRES_HOST_PORT` is only for external tools (DBeaver, pgAdmin, etc.) on the host machine.

---

## Running the Docker Stack

```bash
docker compose up -d
```

To rebuild after code changes:
```bash
docker compose up -d --build
```

### Running services

| Service | Host Port | Description |
|---|---|---|
| Frigate NVR | `5000` | Web UI + stream viewer |
| FastAPI Worker | `8000` | REST API + MQTT listener |
| PostgreSQL | `5435` | Database (port from `.env`) |
| Qdrant | `6333` | Vector DB (face embeddings) |
| Mosquitto MQTT | `1883` | Message broker |
| Dashboard | `3000` | Next.js live dashboard |

### Check container status

```bash
docker compose ps
docker logs frigate --tail 50
docker logs cctv_api --tail 50
```

### Access Frigate Web UI

Open: **`http://localhost:5000`**

The `webcam_c270` camera should appear and display the live stream.

---

## Watchlist Management

### Enroll a face via CLI

```bash
docker exec -it cctv_api python scripts/enroll_face.py \
  --photo /path/photo.jpg \
  --name "Full Name" \
  --nik 3201234567890001 \
  --category blacklist \
  --notes "Reason"
```

Categories: `blacklist`, `whitelist`, `vip`, `staff`

### List enrolled faces

```bash
docker exec -it cctv_api python scripts/enroll_face.py --list
```

### Remove from watchlist

```bash
docker exec -it cctv_api python scripts/enroll_face.py --delete 5
```

### Add a license plate via API

```bash
curl -X POST http://localhost:8000/watchlist/plates \
  -H "Content-Type: application/json" \
  -d '{"plate_text": "B1234XYZ", "category": "blacklist", "notes": "Stolen vehicle"}'
```

---

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/health` | Service health check |
| `GET` | `/events/` | All detection event history |
| `GET` | `/events/plates/search?q=B1234` | Search plates in history |
| `GET` | `/events/faces/watchlist-matches` | Face watchlist match history |
| `GET` | `/watchlist/persons` | List face watchlist |
| `POST` | `/watchlist/persons` | Enroll a new face (multipart/form-data) |
| `DELETE` | `/watchlist/persons/{id}` | Remove from watchlist |
| `GET` | `/watchlist/plates` | List plate watchlist |
| `POST` | `/watchlist/plates` | Add plate to watchlist |
| `DELETE` | `/watchlist/plates/{id}` | Remove plate from watchlist |

Interactive docs: **`http://localhost:8000/docs`**

---

## Benchmark & Testing

```bash
# Test face recognition accuracy and latency
docker exec -it cctv_api python scripts/benchmark.py --face /path/photo.jpg -n 10

# Test ALPR accuracy and latency
docker exec -it cctv_api python scripts/benchmark.py --plate /path/plate_photo.jpg -n 10
```

---

## Troubleshooting

### Webcam error: `device already in use`

Cause: another process (`ffplay`, `ffmpeg`, or a camera app) is holding the device.

Fix:
1. Close all apps using the camera (Teams, Zoom, Windows Camera, ffplay)
2. Open Task Manager → find `ffplay.exe` or `ffmpeg.exe` → End Task
3. Re-run `start_webcam_stream.bat` (the script automatically kills ffplay/ffmpeg)

### Frigate cannot read webcam stream

Check:
1. Is MediaMTX still running? (the mediamtx.exe terminal must stay open)
2. Is `start_webcam_stream.bat` still running? (the bat terminal must stay open)
3. Test the stream from inside the Frigate container:
   ```bash
   docker exec frigate ffplay rtsp://host.docker.internal:8554/webcam
   ```

### PostgreSQL port conflict

Change `POSTGRES_HOST_PORT` in `.env` to an unused port (e.g. `5435`, `5436`).
Restart: `docker compose down && docker compose up -d`

### `libgl1-mesa-glx` not found during build

This package was renamed to `libgl1` in Debian Trixie. `api/Dockerfile` already uses `libgl1`.

### `fast-alpr` version not found

The minimum available version is `0.1.0`. `requirements.txt` already pins `fast-alpr==0.4.0`.

---

## Project Structure

```
ai-vision-cctv/
├── docker-compose.yml          # Service orchestration
├── .env.example                # Environment variable template
├── .gitignore
├── frigate/
│   └── config.yml              # Camera config, detection zones, MQTT
├── mosquitto/
│   └── config/mosquitto.conf   # MQTT broker config
├── db/
│   └── init.sql                # PostgreSQL schema (auto-runs on first container start)
├── api/                        # FastAPI worker service
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── main.py                 # Entry point + MQTT lifecycle
│   ├── config.py               # Settings from env vars
│   ├── database.py             # Async SQLAlchemy setup
│   ├── mqtt_listener.py        # Subscribe Frigate events → route to pipeline
│   ├── models/
│   │   └── events.py           # ORM models (events, watchlist, etc.)
│   ├── pipelines/
│   │   ├── face.py             # InsightFace + Qdrant search/enroll
│   │   ├── alpr.py             # fast-alpr + EasyOCR fallback
│   │   └── crowd.py            # People counter from zone events
│   └── routes/
│       ├── watchlist.py        # REST CRUD for face & plate watchlist
│       └── events.py           # REST history & search
├── scripts/
│   ├── enroll_face.py          # CLI enroll/list/delete faces in watchlist
│   ├── benchmark.py            # Measure AI pipeline latency
│   └── windows/
│       ├── start_webcam_stream.bat  # Push webcam → MediaMTX
│       └── list_cameras.bat         # List Windows camera devices
└── ml_models/                  # Model weights (auto-downloaded, in .gitignore)
```

---

## Roadmap

- [x] **Sprint 1** — Infrastructure: Docker Compose, Frigate, PostgreSQL, Qdrant, Mosquitto, FastAPI boilerplate
- [x] **Sprint 1** — USB Webcam → MediaMTX → Frigate (Windows + Docker)
- [ ] **Sprint 2** — Face recognition pipeline end-to-end (enroll → camera → match → log)
- [ ] **Sprint 3** — ALPR pipeline end-to-end (vehicle → plate detection → log)
- [ ] **Sprint 4** — People counting + Next.js dashboard
- [ ] **Sprint 5** — Benchmark, validation, internal demo

---

## License Notes

This system uses open-source licensed libraries. For **internal use** (operating within a single agency), all libraries can be used freely without restriction.

If this system is to be **sold or deployed to third parties as a commercial product**, some components require license review (YOLOv8: AGPL-3.0; InsightFace pre-trained models: non-commercial for certain models).

---

## Privacy & Data Compliance

This system processes biometric data (faces) and vehicle data, both classified as sensitive personal data. Recommended practices:

- Apply a **data retention policy** (delete snapshots & embeddings after a set period)
- Restrict access — only authorized personnel should enroll new faces or view history
- Document the purpose and legal basis for data processing
