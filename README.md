# Remote File Processing System (Project 03)

I wrote this file processing tool in Python for Project 03. It has a Flask API, a TCP file server, a worker, a console client, and a small web page to watch what is going on. It is not too big and it is easy to run.

## Requirements

You only need Python 3 and `flask` to run this:

pip install flask


That is it. I didn't use any other external libraries. Everything else is just built-in Python (`socket`, `threading`, `hashlib`, `json`, `struct`, `base64`, `datetime`, `os`).

## Files

- `api_server.py`: This is the main server. It runs the API on port 5000, the TCP file server on port 5001, and the WebSocket monitor on port 5003. It also keeps track of the jobs and writes to the log file.
- `rpc_worker.py`: This is the worker on port 5002. When the server sends a job to it, it runs `text_report` or `csv_summary` and saves the JSON report.
- `client.py`: A console client I use to test everything. It makes a job, sends the file, runs it, waits for it to finish, and gets the report back.
- `protocol.py`: Just some helper code so the server and client can send JSON and files over TCP.
- `monitor.html`: A simple page you open in your browser. It shows the job counts and the live log.
- `data/server.log`: The log file that the server writes to.

## How to run

1. First, start the worker with `python rpc_worker.py`. It listens on port 5002.
2. Then start the main server with `python api_server.py`. That opens port 5000 for the API, 5001 for TCP, and 5003 for WebSockets.
3. If you want to see the live monitor, just open `monitor.html` in your browser. It connects to `ws://127.0.0.1:5003` by itself.
4. After that, open a third terminal and run the client:
   - `python client.py --list` shows the operations you can run.
   - `python client.py --op text_report --file ornek.txt` runs a text job.
   - `python client.py --op csv_summary --file ornek_utf8.csv` runs a CSV job.

## Endpoints

- `GET /api/operations`: Shows which operations and file types work.
- `POST /api/jobs`: Makes a new job. It starts in `WAITING_FOR_UPLOAD`.
- `GET /api/jobs/<job_id>`: Shows what state the job is in right now.
- `POST /api/jobs/<job_id>/run`: Tells the worker to start in the background.
- `GET /api/jobs/<job_id>/result`: Sends back the JSON report when the job is done.

## Rules

- You can only use `.txt` files for `text_report` and `.csv` files for `csv_summary`.
- If a file is bigger than 10 MiB, the server rejects it.
- Every upload and download checks the SHA-256 hash. If it doesn't match, it fails.
- You can't run a job before you upload the file. If you try, the server gives back HTTP 409.
- If the client drops during an upload, the server deletes the half file. The job just stays in `WAITING_FOR_UPLOAD`.

## Protocol

Every TCP message starts with a 4-byte length, and then a UTF-8 JSON object comes right after it. When you upload or download, the file bytes come right after the JSON header. For the web page on 5003, the server does a basic WebSocket handshake. Whenever a job changes, it sends a JSON message with the new counts and the log line.

## Log file

Each line in `data/server.log` looks like `[date time] [SERVER] [job_id] ...`. It logs when the server starts, when jobs are made, uploads, downloads, errors, and dropped connections.

## Tests

Screenshots:

- T01.png (T01): I listed the ops with `GET /api/operations` and made a new job. It started in `WAITING_FOR_UPLOAD`.
- T02.png (T02): I sent `ornek.txt` over TCP so it became `READY`. Then I ran it, waited for `COMPLETED`, and got the result.
- T03.png (T03): Both `text_report` and `csv_summary` worked fine. You can see the worker, server, and client terminals together.
- T04.png (T04): I printed `csv_summary.json` from the downloads folder to check if it matched the API result. It did.
- T05.png (T05): I sent a bunch of bad requests (wrong op, fake job, bad file type, broken JSON, >10 MiB file, wrong hash, run before upload). The server caught all of them and still returned HTTP 200 at the end.
- T06.png (T06): I ran two clients at the same time in two windows. Both got their own job IDs and downloaded their own reports.
- T07.png (T07): I cut the TCP connection during an upload. The half file was deleted, the job stayed `WAITING_FOR_UPLOAD`, and the drop was in `data/server.log`.
- T08.png (T08): This is the bonus WebSocket page (`monitor.html`) on port 5003. The counts and log updated live while two jobs ran.
