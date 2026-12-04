# Remote File Processing System (Project 03)

This is my Project 03 submission for CEN437. Basically it lets a client send a `.txt` or `.csv` file to a server, have a separate worker crunch the stats on it, and pull back a JSON report. I also threw in a small WebSocket page so I could watch the jobs go through in the browser instead of staring at terminal logs.

## Setup

You need Python 3 and `flask`:

pip install flask


I didn't install anything else for the sockets or the WebSocket side, all of that is written with the normal Python libraries (`socket`, `threading`, `hashlib`, `struct`, `base64`, `json`, `datetime`, `os`).

## What is in the folder

- `api_server.py` is the main file. It handles the Flask routes on 5000, listens for TCP file uploads/downloads on 5001, and runs the WebSocket monitor on 5003. It writes everything to `data/server.log` as well.
- `rpc_worker.py` runs separately on 5002. Whenever `api_server.py` calls it, it opens the uploaded file, runs `text_report` or `csv_summary`, and writes out the JSON result.
- `client.py` is the terminal client I used to test the whole thing, from creating a job to downloading the report.
- `protocol.py` just holds the framing helpers so I didn't have to copy-paste the 4-byte length prefix logic into every file.
- `monitor.html` is the bonus page. Nothing fancy, just four counters at the top and a live event feed underneath.
- `data/server.log` gets created automatically when the server runs.

## How to run

You will need three terminals open in the project folder.

1. Start the worker first with `python rpc_worker.py` (port 5002). Make sure this is up before running any jobs, otherwise the RPC call just fails.
2. Start the server with `python api_server.py`. That brings up 5000, 5001, and 5003 at the same time.
3. If you want to watch the bonus monitor, open `monitor.html` now. If you opened it before starting `api_server.py` it will say Disconnected, so just hit F5 after the server is up.
4. Use the third terminal for the client:
   - `python client.py --list`
   - `python client.py --op text_report --file ornek.txt`
   - `python client.py --op csv_summary --file ornek_utf8.csv`

## REST endpoints

- `GET /api/operations` gives back the list of ops (`text_report`, `csv_summary`) and which file extensions they take.
- `POST /api/jobs` creates a new job and puts it in `WAITING_FOR_UPLOAD`.
- `GET /api/jobs/<job_id>` returns where the job is at right now.
- `POST /api/jobs/<job_id>/run` kicks off the worker in a background thread so the HTTP call doesn't block.
- `GET /api/jobs/<job_id>/result` returns the finished JSON once the status hits `COMPLETED`.

## Checks and limits

- `text_report` only takes `.txt` and `csv_summary` only takes `.csv`, anything else gets rejected.
- Files bigger than 10 MiB are blocked during upload.
- Both uploads and downloads check the SHA-256 hash. If a single byte is off, the transfer fails.
- Trying to call `/run` before uploading the file returns HTTP 409.
- If a client kills the connection halfway through an upload, the server deletes the broken temp file and leaves the job in `WAITING_FOR_UPLOAD`.

## Wire format and logs

On the TCP side (file transfer and RPC), every control message has a 4-byte big-endian length in front of a UTF-8 JSON payload. When a file is being uploaded or downloaded, the raw bytes go right after that JSON header. For the browser monitor on 5003, I did the RFC 6455 handshake manually with `hashlib` and `base64` and push a small JSON update whenever a job changes state.

Server logs go into `data/server.log` as `[date time] [SERVER] [job_id] ...` covering startup, job creation, transfers, errors, and mid-upload drops.

## Test screenshots

- T01.png: Checked `GET /api/operations` and made a new job, came back as `WAITING_FOR_UPLOAD`.
- T02.png: Uploaded `ornek.txt` over TCP so it turned `READY`, triggered `/run`, polled until `COMPLETED`, and grabbed the result.
- T03.png: Ran both `text_report` and `csv_summary` end to end with the worker, server, and client terminals side by side.
- T04.png: Printed the saved `csv_summary.json` from the downloads folder to make sure it matched what the API returned.
- T05.png: Threw a bunch of bad inputs at the server (bad op, nonexistent job, wrong extension, malformed REST and TCP JSON, run before upload, >10 MiB file, wrong SHA-256). Everything returned proper errors and the server stayed alive with HTTP 200 at the end.
- T06.png: Launched two clients at the same time in separate windows. Each got its own job ID and pulled down its own report without mixing anything up.
- T07.png: Cut the socket in the middle of an upload. The partial file got cleaned up, the job stayed `WAITING_FOR_UPLOAD`, and the drop showed up in `data/server.log`.
- T08.png: Opened `monitor.html` on port 5003 and ran two jobs. The Total/Completed counters and event rows updated live.
