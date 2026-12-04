# Remote File Processing System (REST API + TCP File Transfer + RPC + WebSocket)

**Student Name:** Rohat Sarıgül  
**Student ID:** 2022556051  
**Course:** CEN437 - Network Programming  

## Overview

This project implements a multi-service file processing system in Python. Clients create jobs through a REST API, upload input files over a raw TCP socket with SHA-256 verification, trigger asynchronous processing on a separate RPC worker, and download the generated JSON report. An optional WebSocket server provides real-time job monitoring in the browser.

## System Architecture

| Component | File | Protocol | Default Port | Description |
| :--- | :--- | :--- | :--- | :--- |
| **API & File Server** | `api_server.py` | HTTP (Flask) | `5000` | Manages job lifecycle, metadata, and REST endpoints. |
| **TCP File Transfer** | `api_server.py` | Raw TCP | `5001` | Handles length-prefixed JSON headers + binary upload/download with SHA-256 checks. |
| **RPC Worker** | `rpc_worker.py` | Raw TCP (JSON-RPC) | `5002` | Executes `text_report` (`.txt`) and `csv_summary` (`.csv`) jobs and writes JSON reports. |
| **Live Monitor (Bonus)** | `api_server.py` + `monitor.html` | WebSocket (RFC 6455) | `5003` | Pushes live job state transitions and counters to connected browsers. |
| **CLI Client** | `client.py` | HTTP + TCP | — | End-to-end command-line client for creating, uploading, running, and downloading jobs. |
| **Protocol Helper** | `protocol.py` | — | — | Shared 4-byte length-prefixed JSON framing and streaming utilities. |

## Requirements

- Python 3.10+
- Flask (`pip install flask`)

*(All TCP, RPC, SHA-256, and WebSocket features use Python's standard library.)*

## How to Run

Open three separate terminals in the project directory and start the services in order:

**1. Start the RPC Worker (Port 5002):**
```bash
python rpc_worker.py
2. Start the API, File Transfer & WebSocket Server (Ports 5000, 5001, 5003):

Bash
python api_server.py
3. Run the CLI Client:

Bash
# List supported operations
python client.py --list

# Run a text report job
python client.py --op text_report --file ornek.txt

# Run a CSV summary job
python client.py --op csv_summary --file ornek_utf8.csv
4. Live Monitor (Optional Bonus):
Open monitor.html directly in a web browser while api_server.py is running. It connects to ws://127.0.0.1:5003 and displays live job counts and event logs.

REST API Endpoints
GET /api/operations — Lists available operations and allowed file extensions.

POST /api/jobs — Creates a new job (WAITING_FOR_UPLOAD).

GET /api/jobs/<job_id> — Returns current job status and metadata.

POST /api/jobs/<job_id>/run — Starts asynchronous RPC processing (PROCESSING).

GET /api/jobs/<job_id>/result — Returns the completed JSON report (COMPLETED).

Test Verification (T01–T08)
All test scenarios were executed and verified with screenshots included in the submission:

T01 (T01.png): Operation discovery (GET /api/operations) and job creation (WAITING_FOR_UPLOAD).

T02 (T02.png): TCP file upload with SHA-256 verification (READY), execution trigger (PROCESSING), polling, and completion (COMPLETED).

T03 (T03.png): End-to-end execution of both text_report and csv_summary across worker, server, and client terminals.

T04 (T04.png): Verification of downloaded JSON report content (downloads/<job_id>_csv_summary.json).

T05 (T05.png): Error handling for invalid requests (unknown operation, unknown job, unsupported extension, malformed REST JSON, run before upload, >10 MiB file, SHA-256 mismatch, malformed TCP JSON) while server remains operational.

T06 (T06.png): Concurrent execution of two independent clients with separate job_ids and isolated report downloads.

T07 (T07.png): Mid-upload client disconnect handling — job stays WAITING_FOR_UPLOAD, partial file is cleaned up, disconnect is logged in data/server.log, and server stays healthy.

T08 (T08.png): Bonus WebSocket live monitor (monitor.html) showing real-time connection, job counters, and full lifecycle events over port 5003.
