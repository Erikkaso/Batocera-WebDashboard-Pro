# Testing Guide — Batocera WebDashboard Pro

## Overview

The dashboard has **two operating modes**, both of which are testable:

| Mode | Description | Port |
|-------|-------------|------|
| **Remote** | Runs on an external device (e.g. a Mac), connects to Batocera via SSH | `8091` |
| **Native** | Runs directly on the Batocera machine, reads files locally | `8092` |

Most dashboard behavior can be tested without a real Batocera system. The mock
containers provide the filesystem, commands, and fixture data; real
`gameStart` / `gameStop` event capture still requires Batocera.

---

## Project Structure

```
Batocera-WebDashboard-Pro/
│
├── server.py                    # Remote server (Flask + paramiko SSH)
├── Dockerfile                   # Docker image for remote mode
├── requirements.txt             # Python dependencies (Flask, paramiko, ...)
├── public/                      # Frontend (HTML/CSS/JS)
│   ├── index.html
│   ├── js/app.js                # Main frontend logic
│   ├── js/systems.js            # System configuration
│   └── css/main.css
│
├── batocera-native/             # Native mode (runs on Batocera itself)
│   ├── server.py                # Reads /proc, /userdata/ directly — no SSH
│   ├── game_sessions.py         # Records and aggregates play sessions in SQLite
│   ├── Dockerfile               # Docker image for native mode
│   ├── public/
│   │   └── js/graphics.js       # Play Stats frontend
│   └── testdata/database.db     # Populated analytics fixture for manual tests
│
├── tests/
│   └── batocera-mock/           # Mock container simulating Batocera
│       ├── Dockerfile           # Debian + openssh-server + fake filesystem
│       └── roms/
│           ├── snes/gamelist.xml
│           └── nes/gamelist.xml
│
├── install.sh                   # Unified Remote, Docker, and Native installer
├── docker-compose.test.yml      # Test environment (all 3 containers)
├── docker/docker-compose.yml    # Production (remote mode only)
└── TESTING.md                   # This file
```

---

## What the Mock Simulates

The `batocera-mock` container is a Debian container with:

- **SSH server** on port `22` (internal) / `2299` (host)
  - User: `root`, password: `linux`
- **Fake filesystem:**
  ```
  /userdata/roms/snes/     → SuperMarioWorld.sfc, DonkeyKongCountry.sfc, Zelda.sfc
  /userdata/roms/nes/      → SuperMarioBros.nes, Contra.nes, Castlevania.nes
  /userdata/roms/gba/      → PokemonFireRed.gba, MetroidFusion.gba
  /userdata/roms/n64/      → MarioKart64.z64
  /userdata/roms/psx/      → FinalFantasy7.chd
  /userdata/system/batocera.conf
  /userdata/system/logs/emulationstation.log
  /sys/class/thermal/thermal_zone0/temp  → 55000 (= 55°C)
  ```
- **Gamelist metadata** in `gamelist.xml` for snes + nes (name, developer, description)
- **Native playtime data** in `batocera-native/testdata/database.db`, copied into
  the Native image so the Play Stats charts can be tested without launching games
- **Fake Batocera commands:** `batocera-version`, `batocera-settings-set`, `batocera-save-overlay`, `batocera-audio`
- **Real `/proc/stat` and `/proc/meminfo`** (from the container OS) → CPU/RAM stats are real

---

## Starting the Test Environment

```bash
# Build and start all containers (in the background)
docker compose -f docker-compose.test.yml up --build -d

# Start only a single mode
docker compose -f docker-compose.test.yml up --build -d dashboard-remote
docker compose -f docker-compose.test.yml up --build -d dashboard-native

# Stop containers
docker compose -f docker-compose.test.yml down
```

### Services reachable after startup:

| Service | URL | What to test |
|---------|-----|-----------|
| Remote dashboard | http://localhost:8091 | Full SSH-based connection |
| Native dashboard | http://localhost:8092 | Direct file access |
| Mock SSH directly | `ssh root@localhost -p 2299` (password: `linux`) | Check the mock filesystem |

> **Note:** The native server internally runs on port 8989 (hardcoded in `batocera-native/server.py`).
> The mapping `8092:8989` in the compose file makes it reachable on port 8092.

---

## Automated Tests

The test script `tests/run_tests.py` automatically checks all API endpoints for both modes.

### Prerequisites

- Python 3.8+ (no install needed — stdlib only)
- Running containers (the stack must already be started)
- Optional: `sshpass` for SSH tests (`brew install sshpass` on Mac)

### Running the Tests

```bash
# Start stack + tests + stop stack (all in one)
docker compose -f docker-compose.test.yml up --build -d
python3 tests/run_tests.py
docker compose -f docker-compose.test.yml down

# Or: tests + automatic stop
python3 tests/run_tests.py --stop-after

# Automatically start the stack, test, and stop it
python3 tests/run_tests.py --start-stack --stop-after

# Test only one mode
python3 tests/run_tests.py --remote-only
python3 tests/run_tests.py --native-only
```

### What Is Tested

| Test | Description |
|------|-------------|
| Health / SSH status | Remote is connected to the mock |
| System list | snes, nes, gba, n64, psx present |
| Loading ROMs | Game list appears with metadata from gamelist.xml |
| File browser | /userdata listing works |
| Logs | EmulationStation log readable |
| Batocera version | `batocera-linux 40 (20240101)` |
| Settings | Host/user fields present |
| Docker installer | Compose env, port mapping, and healthcheck correct |
| Native health | Mode = "native" |
| Native ROMs | Metadata from gamelist.xml correct |
| SSH mock | Port 2299 reachable, filesystem visible |

### Example Output

```
Batocera WebDashboard Pro — Automated Tests
Remote: http://localhost:8091  |  Native: http://localhost:8092

Remote Mode (http://localhost:8091)
  [PASS] Health endpoint returns 200
  [PASS] SSH status is 'connected'
  [PASS] SNES ROMs list is non-empty — got 3 ROMs
  [PASS] ROM developer not 'Unknown' — dev=Nintendo
  ...

Results: 101/101 passed  All tests passed!
```

---

## Manual Test Checklist

### Remote Mode (http://localhost:8091)

- [ ] **Dashboard loads** — Batocera version, CPU%, RAM%, temperature visible
- [ ] **ROM library** — All 5 systems (snes, nes, gba, n64, psx) appear in the dropdown
- [ ] **Load ROM** → select system → game list appears with names from gamelist.xml
- [ ] **Search function** → enter "mario" → only Mario games shown
- [ ] **Game modal** → click a ROM → popup with name, developer, description
- [ ] **File browser** → navigate `/userdata` → folders and files visible
- [ ] **Terminal** → enter a command (e.g. `ls /userdata/roms`) → output appears
- [ ] **Logs** → switch log type → content appears
- [ ] **SSH status** → top right shows "Connected"
- [ ] **Settings** → host/user/pass displayed (no real password visible)
- [ ] **Controls** → Vol+/Vol-/Reboot/Shutdown buttons present (do **not** click Reboot/Shutdown during testing)

### Native Mode (http://localhost:8092)

- [ ] **Dashboard loads** — Settings tab not visible (no SSH setup needed)
- [ ] **ROM library** — Systems loaded from `/userdata/roms/`
- [ ] **Stats stream** — CPU/RAM/temp update every 2 seconds
- [ ] **Batocera version** — Shows "batocera-linux 40 (20240101)"
- [ ] **Play Stats** — Monthly, rolling seven-day, weekday, and start-time charts render from the SQLite fixture
- [ ] **Most-played game** — Name, total time, and session count appear
- [ ] **Analytics filters** — System and date filters update the charts; Clear restores all data

---

## Native Play Stats

The Native test image contains a populated `database.db`, so the endpoint and
dashboard can be inspected immediately:

```bash
# All fixture data
curl http://localhost:8092/api/database

# Filter by system and inclusive date range
curl "http://localhost:8092/api/database?system=snes&date_from=2026-01-01&date_to=2026-12-31"
```

The response contains:

- `top_game`: name, total hours, and session count for the filtered data
- `month`: up to eight games played since the first day of the current month
- `week`: up to eight games played in the rolling seven-day window
- `days`: total hours grouped from Monday through Sunday
- `hours`: total hours grouped by session start hour

On a real Batocera system, verify the Native installer created the required
files and made the event hook executable:

```bash
test -f /userdata/system/interface-pro/game_sessions.py
test -f /userdata/system/interface-pro/database.db
test -x /userdata/system/scripts/get_game_data.sh
```

The generated hook stores `gameStart` temporarily and writes a database row on
`gameStop` only when the session lasted at least five minutes.

---

## API Endpoints

### Remote server

| Method | Path | Description |
|---------|------|-------------|
| GET | `/health` | SSH connection status |
| GET | `/api/stats/stream` | SSE stream: CPU, RAM, temp (every 2s) |
| GET | `/api/systems` | List of all ROM folders |
| GET | `/api/roms?system=snes` | ROMs of a system with metadata |
| GET | `/api/media?path=/userdata/...` | Image file via SFTP |
| GET | `/api/status` | Uptime + disk usage |
| GET | `/api/status/system` | Batocera version |
| GET | `/api/logs?type=es` | Logs (es, boot, syslog) |
| POST | `/api/command` | Execute SSH command (body: `{"cmd": "..."}`) |
| GET | `/api/files/list?dir=/userdata` | Directory listing |
| POST | `/api/files/delete` | Delete file (body: `{"path": "..."}`) |
| POST | `/api/files/upload` | Upload file (multipart) |
| GET | `/api/files/download?path=...` | Download file |
| GET | `/api/settings` | Display SSH credentials |
| POST | `/api/settings` | Save SSH credentials |
| GET | `/api/systems/<system>` | batocera.conf settings for a system |
| POST | `/api/systems/<system>` | Write settings |
| POST | `/api/system/control` | Action: stop-game, volume-up/down, reboot, shutdown |

### Native-only additions

| Method | Path | Description |
|---------|------|-------------|
| GET | `/api/database` | Aggregated playtime statistics |
| GET | `/api/database?system=snes` | Statistics filtered by system |
| GET | `/api/database?date_from=YYYY-MM-DD&date_to=YYYY-MM-DD` | Statistics filtered by an inclusive date range |

---

## Environment Variables (Remote Mode)

| Variable | Default | Description |
|----------|----------|-------------|
| `BATOCERA_HOST` | `192.168.1.100` | IP/hostname of the Batocera machine |
| `BATOCERA_PORT` | `22` | SSH port |
| `BATOCERA_USER` | `root` | SSH user |
| `BATOCERA_PASS` | `linux` | SSH password |
| `PORT` | `8080` | Web server port |

For the test environment, these are already set in `docker-compose.test.yml` (`BATOCERA_HOST=batocera-mock`).

For the production Docker variant, the installer explicitly uses `docker/.env`:

```bash
docker compose --env-file docker/.env --project-directory docker -f docker/docker-compose.yml up -d
```

---

## Known Limitations in Testing

- **Cover images:** The mock ROMs have no real images — the `🎮` placeholder appears instead of covers (expected behavior)
- **Reboot/Shutdown:** Work within the mock container (`batocera-mock` restarts / shuts down) — **do not click during testing**
- **Game launcher:** No game can actually be launched, `retroarch` is not installed
- **Session event hook:** Containers do not emit Batocera `gameStart` / `gameStop` events; the Native analytics UI uses the bundled SQLite fixture instead
- **Analytics automation:** `tests/run_tests.py` does not currently assert `/api/database` or the Play Stats UI; use the manual checks above
- **Writing batocera.conf:** Works in the mock, but changes disappear when the container restarts

---

## Branch Strategy

- `main` — production branch
- `feature/fixes-and-tests` — current development branch (security fixes + test setup)

Before merging into `main`:
1. Go through all items in the manual checklist
2. `python3 -m py_compile server.py` — no syntax errors
3. Both modes (remote + native) must start cleanly
