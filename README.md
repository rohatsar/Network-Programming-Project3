# Remote File Processing System (Project 03)

A file processing system I wrote in Python. It comes with a Flask REST API, a raw TCP file transfer server, an RPC worker, a console client, and a WebSocket page for live monitoring.

## Requirements

Python 3 and `flask` for the REST API:

pip install flask


Everything else uses the standard library (`socket`, `threading`, `hashlib`, `json`, `struct`, `base64`, `datetime`, `os`).

## Files

- `api_server.py`: the main server. It runs the Flask API on port 5000, the TCP file server on port 5001, and the WebSocket monitor on port 5003. It also tracks job states and writes the server log.
- `rpc_worker.py`: the worker on port 5002. It takes RPC requests from the server, runs `text_report` or `csv_summary` on the uploaded file, and saves the JSON report.
- `client.py`: the console client. It creates a job, uploads the file over TCP, triggers the worker, polls until the job is done, and downloads the report.
- `protocol.py`: helper functions for 4-byte length-prefixed JSON messages and streaming files over TCP sockets.
- `monitor.html`: the live monitoring page (total, active, completed, failed counts and event log).
- `data/server.log`: the log file written by the server.

## How to run

1. Start the worker with `python rpc_worker.py`. It listens on `127.0.0.1:5002` by default.
2. Start the main server with `python api_server.py`. This starts the REST API on 5000, the TCP file server on 5001, and the WebSocket server on 5003.
3. Open `monitor.html` in a browser if you want to watch the jobs live. It connects to `ws://127.0.0.1:5003` automatically.
4. Run the client in a third terminal:
   - `python client.py --list` to see the supported operations.
   - `python client.py --op text_report --file ornek.txt` for a text file.
   - `python client.py --op csv_summary --file ornek_utf8.csv` for a CSV file.

## Endpoints

- `GET /api/operations` shows the supported operations and allowed file extensions.
- `POST /api/jobs` creates a new job in `WAITING_FOR_UPLOAD` state.
- `GET /api/jobs/<job_id>` returns the current status of the job.
- `POST /api/jobs/<job_id>/run` starts the RPC worker in a background thread.
- `GET /api/jobs/<job_id>/result` returns the JSON report once the job is `COMPLETED`.

## Rules

- Only `.txt` files are accepted for `text_report` and `.csv` files for `csv_summary`.
- Files larger than 10 MiB are rejected on upload.
- Every upload and download checks the SHA-256 hash. If it does not match, the transfer fails.
- A job cannot be run before its file is uploaded (returns HTTP 409).
- If a client disconnects in the middle of an upload, the partial file is deleted and the job stays in `WAITING_FOR_UPLOAD`.

## Protocol

TCP messages between the client, server, and worker use a 4-byte big-endian length prefix followed by a UTF-8 JSON object. For `UPLOAD` and `DOWNLOAD`, the raw file bytes come right after the JSON header. The WebSocket server on port 5003 does a standard RFC 6455 handshake and sends JSON packets with the current stats and event details whenever a job state changes.

## Log file

Each line in `data/server.log` looks like `[date time] [SERVER] [job_id] ...`. It records server startup, job creation, uploads, downloads, errors, and mid-upload disconnects.

## Tests

Screenshots:

- T01.png (T01): Listing operations with `GET /api/operations` and creating a job in `WAITING_FOR_UPLOAD` state.
- T02.png (T02): Uploading `ornek.txt` over TCP (`READY`), running the job (`PROCESSING`), polling until `COMPLETED`, and getting the result.
- T03.png (T03): Running both `text_report` and `csv_summary` across the worker, server, and client terminals.
- T04.png (T04): Printing the downloaded `csv_summary.json` file to check that it matches the REST result.
- T05.png (T05): Sending invalid requests (unknown operation, missing job, wrong extension, bad REST JSON, run before upload, >10 MiB file, wrong SHA-256, bad TCP JSON) and checking that the server still returns HTTP 200.
- T06.png (T06): Running two clients at the same time in two windows. Both finish with different job IDs and download their own reports.
- T07.png (T07): Closing the TCP connection mid-upload. The partial file is removed, the job stays `WAITING_FOR_UPLOAD`, the disconnect is logged in `data/server.log`, and the server stays up.
- T08.png (T08): Bonus WebSocket page (`monitor.html`) on port 5003 showing live counte
