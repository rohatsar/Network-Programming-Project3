# Remote File Processing System (Project 03)

I wrote this Python program for Project 03. It is a small system. It has a Flask API, a TCP file server, and a worker. I also made a console client and a web page to watch the jobs. You can start it easily.

## Requirements

You only need Python 3 and `flask` to run it:

pip install flask


That is all. I did not use any other packages. Everything else is just built-in Python (`socket`, `threading`, `hashlib`, `json`, `struct`, `base64`, `datetime`, `os`).

## Files

- `api_server.py`: This is the main server. It runs the API on 5000. It also runs the file server on 5001 and the WebSocket on 5003. It keeps track of the jobs and writes to the log.
- `rpc_worker.py`: The worker works on port 5002. The server sends a job to it. Then it runs `text_report` or `csv_summary` and saves the JSON file.
- `client.py`: This is the console client. I use it to test the whole thing. It makes a job, sends the file, runs it, and waits. When it is done, it gets the report back.
- `protocol.py`: Just some helper code. The server and the client use it to send JSON and files over TCP.
- `monitor.html`: An HTML page for the browser. You can see the job numbers and logs here.
- `data/server.log`: The log file that the server writes to.

## How to run

1. First, start the worker with `python rpc_worker.py`. It listens on 5002.
2. Next, start the main server with `python api_server.py`. It opens 5000 for the API, 5001 for TCP, and 5003 for the web page.
3. If you want to watch the jobs, open `monitor.html` in a browser. It connects to `ws://127.0.0.1:5003` on its own.
4. Now open a third terminal and run the client:
   - `python client.py --list` shows the jobs you can run.
   - `python client.py --op text_report --file ornek.txt` runs a text job.
   - `python client.py --op csv_summary --file ornek_utf8.csv` runs a CSV job.

## How the API works

- `GET /api/operations`: Shows which jobs and file types work.
- `POST /api/jobs`: Makes a new job. It starts in `WAITING_FOR_UPLOAD`.
- `GET /api/jobs/<job_id>`: Shows where the job is right now.
- `POST /api/jobs/<job_id>/run`: Tells the worker to start in the background.
- `GET /api/jobs/<job_id>/result`: Gives back the JSON report when the job is done.

## Rules

- You can only use `.txt` files for `text_report`. For `csv_summary`, you must use `.csv` files.
- The server does not accept files bigger than 10 MiB.
- Every upload and download checks the SHA-256 hash. If it does not match, it fails.
- You cannot run a job before you send the file. The server sends back HTTP 409.
- If the client drops during an upload, the server deletes the half file. The job just stays in `WAITING_FOR_UPLOAD`.

## Protocol

Every TCP message starts with a 4-byte length. Then a UTF-8 JSON object comes right after it. When you upload or download, the file bytes come right after the JSON header. For the web page on 5003, the server does a normal WebSocket handshake. When a job status changes, the server sends the new numbers and log to the page as JSON.

## Log file

Each line in `data/server.log` looks like `[date time] [SERVER] [job_id] ...`. It logs when the server starts and when jobs are made. It also logs uploads, downloads, errors, and drops.

## Tests

Screenshots:

- T01.png (T01): I listed the ops with `GET /api/operations`. Then I made a new job and it started in `WAITING_FOR_UPLOAD`.
- T02.png (T02): I sent `ornek.txt` over TCP so it turned `READY`. Then I ran it, waited until `COMPLETED`, and got the result.
- T03.png (T03): Both `text_report` and `csv_summary` worked fine. You can see the worker, server, and client windows together.
- T04.png (T04): I opened `csv_summary.json` in the downloads folder. It was the same as the API result.
- T05.png (T05): I sent a bunch of bad requests (wrong op, fake job, bad file type, broken JSON, >10 MB file, wrong hash, run before upload). The server caught all of them. It did not crash and still gave HTTP 200 at the end. 
- T06.png (T06): I ran two clients at the same time in two windows. Both got their own job IDs and pulled the right files.
- T07.png (T07): I stopped the upload in the middle. The server deleted the broken file. The job stayed `WAITING_FOR_UPLOAD` and the server wrote this to `data/server.log`.
- T08.png (T08): This is the bonus WebSocket page (`monitor.html`) on 5003.The numbers and logs changed on the screen while two jobs were working.
