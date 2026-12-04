# Remote File Processing System (Project 03)

This is a small file tool I wrote in Python. It has a Flask API, a TCP file server, a worker, a console client, and a web page to watch jobs. It is pretty simple to run.

## Requirements

You just need Python 3 and `flask`:

pip install flask


That is all. Everything else comes with Python (`socket`, `threading`, `hashlib`, `json`, `struct`, `base64`, `datetime`, `os`).

## Files

- `api_server.py`: This is the main server. It runs the API on 5000, the file server on 5001, and the WebSocket page on 5003. It also saves the log file.
- `rpc_worker.py`: This one listens on 5002. When the server sends a job, the worker runs `text_report` or `csv_summary` and saves the JSON report.
- `client.py`: A console tool to run the whole flow. It makes a job, sends the file, runs it, waits, and pulls the report back.
- `protocol.py`: Just a few helper functions so the server and client can send JSON and files over TCP.
- `monitor.html`: A small page for the browser. It shows the job counts and the live log.
- `data/server.log`: The log file that the server writes to.

## How to run

1. First, start the worker with `python rpc_worker.py`. It listens on port 5002.
2. Next, run `python api_server.py`. That starts the API on 5000, TCP on 5001, and WebSocket on 5003.
3. If you want to watch the jobs in a browser, open `monitor.html`. It connects to `ws://127.0.0.1:5003` on its own.
4. Now open a third terminal and run the client:
   - `python client.py --list` shows what jobs you can run.
   - `python client.py --op text_report --file ornek.txt` runs a text job.
   - `python client.py --op csv_summary --file ornek_utf8.csv` runs a CSV job.

## Endpoints

- `GET /api/operations`: Shows which jobs and file types you can use.
- `POST /api/jobs`: Makes a new job. It starts in `WAITING_FOR_UPLOAD`.
- `GET /api/jobs/<job_id>`: Lets you check where the job is right now.
- `POST /api/jobs/<job_id>/run`: Tells the worker to start in the background.
- `GET /api/jobs/<job_id>/result`: Gives back the JSON report once the job is done.

## Rules

- You can only send `.txt` files for `text_report` and `.csv` files for `csv_summary`.
- If a file is over 10 MiB, the server says no.
- Every upload and download checks the SHA-256 hash. If it is wrong, it fails.
- You cannot run a job before you send the file. The server sends back HTTP 409.
- If the client drops in the middle of an upload, the server deletes the half file. The job just stays in `WAITING_FOR_UPLOAD`.

## Protocol

All TCP messages start with a 4-byte length, and then a UTF-8 JSON object comes right after. When you upload or download, the raw file bytes follow the JSON header. For the web page on port 5003, the server does a normal WebSocket handshake. Whenever a job changes, it pushes a small JSON message with the new counts and log line.

## Log file

Each line in `data/server.log` looks like `[date time] [SERVER] [job_id] ...`. It keeps track of when the server starts, when jobs are made, uploads, downloads, errors, and dropped connections.

## Tests

Screenshots:

- T01.png (T01): I listed the ops with `GET /api/operations` and made a new job. It started in `WAITING_FOR_UPLOAD`.
- T02.png (T02): Here I sent `ornek.txt` over TCP so it turned `READY`. Then I ran it, waited until `COMPLETED`, and got the result.
- T03.png (T03): Both `text_report` and `csv_summary` ran fine. You can see the worker, server, and client windows together.
- T04.png (T04): I printed `csv_summary.json` from the downloads folder to see if it matched the API output. It did.
- T05.png (T05): I sent a bunch of bad requests (wrong op, fake job, bad file type, broken JSON, >10 MiB file, wrong hash, run before upload). The server caught all of them and still gave HTTP 200 at the end.
- T06.png (T06): Two clients ran at the exact same time in two windows. Both got their own job IDs and pulled the right files.
- T07.png (T07): I cut the TCP link during an upload. The half file was gone, the job stayed `WAITING_FOR_UPLOAD`, and the drop was in `data/server.log`.
- T08.png (T08): This is the bonus WebSocket page (`monitor.html`) on 5003. The counts and
