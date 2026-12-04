# Remote File Processing System (Project 03)

This is a remote file processing program implemented in Python. It uses Flask API, TCP file server, worker on another port, console client and a little HTML page to monitor the process. This implementation is relatively compact and easily runnable.

## Requirements

The only requirements are Python 3 and `flask`. To install it:

pip install flask


That's all. No additional libraries were used except built-in Python (`socket`, `threading`, `hashlib`, `json`, `struct`, `base64`, `datetime`, `os`).

## Files

- `api_server.py`: the main server program. Runs API on port 5000, TCP file server on port 5001, WebSocket monitor on port 5003 and keeps track of the jobs and writes to the log file.
- `rpc_worker.py`: the worker on port 5002. Receives job from the server and executes either `text_report` or `csv_summary` and stores the JSON report.
- `client.py`: a console client to test the system. Generates the job, sends the file, executes the job, waits until it finishes and receives the report.
- `protocol.py`: helper functions to communicate through TCP using JSON and files.
- `monitor.html`: a very simple HTML page that you can open in your browser. It displays the job statistics and live log.
- `data/server.log`: the log file written by the server.

## How to run

1. Start the worker first with `python rpc_worker.py`. Listens on port 5002 by default.
2. Start the main server with `python api_server.py`. Opens port 5000 for the API, 5001 for TCP file transfer and 5003 for WebSockets.
3. Open `monitor.html` in a browser if you want to watch the jobs live. Connects to `ws://127.0.0.1:5003` automatically.
4. Open a third terminal and run the client:
   - `python client.py --list` to see available operations.
   - `python client.py --op text_report --file ornek.txt` for a text file.
   - `python client.py --op csv_summary --file ornek_utf8.csv` for a CSV file.

## Endpoints

- `GET /api/operations`: lists supported operations and allowed extensions.
- `POST /api/jobs`: creates a new job in `WAITING_FOR_UPLOAD` state.
- `GET /api/jobs/<job_id>`: returns the current status of the job.
- `POST /api/jobs/<job_id>/run`: starts the worker in a background thread.
- `GET /api/jobs/<job_id>/result`: returns the JSON report when the job is done.

## Rules

- Only `.txt` files work for `text_report` and `.csv` files for `csv_summary`.
- Files larger than 10 MiB are rejected by the server.
- Every upload and download checks the SHA-256 hash. Fails if it does not match.
- A job cannot be started before the file is uploaded (returns HTTP 409).
- If the client disconnects during an upload, the partial file is deleted and the job stays in `WAITING_FOR_UPLOAD`.

## Protocol

TCP messages start with a 4-byte length prefix followed by a UTF-8 JSON object. During upload and download, raw file bytes come right after the JSON header. The WebSocket server on port 5003 performs a standard handshake and pushes a JSON packet with the updated counts and log entry whenever a job state changes.

## Log file

Each line in `data/server.log` has the format `[date time] [SERVER] [job_id] ...`. Records server startup, job creation, uploads, downloads, errors and dropped connections.

## Tests

Screenshots:

- T01.png (T01): Listed operations with `GET /api/operations` and created a new job in `WAITING_FOR_UPLOAD` state.
- T02.png (T02): Uploaded `ornek.txt` over TCP (`READY`), ran the job (`PROCESSING`), waited until `COMPLETED` and got the result.
- T03.png (T03): Executed both `text_report` and `csv_summary` and checked the worker, server and client terminals together.
- T04.png (T04): Printed the downloaded `csv_summary.json` file to verify it matches the API result.
- T05.png (T05): Tested invalid requests (wrong op, unknown job, unsupported extension, broken JSON, >10 MiB file, wrong hash, run before upload) and checked that the server still returns HTTP 200.
- T06.png (T06): Ran two clients at the same time in separate windows. Both finished with their own job IDs and downloaded their own reports.
- T07.png (T07): Closed the TCP connection mid-upload. Partial file was removed, job stayed `WAITING_FOR_UPLOAD`, disconnect was written to `data/server.log` and server kept running.
- T08.png (T08): Bonus WebSocket page (`monitor.html`) on port 5003 showing live counters and event logs while two jobs run.
