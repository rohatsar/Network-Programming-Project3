CEN437 Project 3

Rohat Sarigul - 2022556051

## What this project does

For this assignment, I wrote a Python program that processes text and CSV files over a network. The idea is pretty straightforward. A client sends a request to create a job over HTTP, then sends the actual file through a TCP socket. After that, a separate worker picks up the job, runs the calculation, and saves a JSON report. When the worker is done, the client pulls the report back down. I also made a small HTML page that uses WebSockets so I can watch what is happening in my browser while the jobs run.

## How the code is split up

I kept the code in five main files. The main server is `api_server.py`, and it handles the Flask API on port 5000, the TCP file server on port 5001, and the WebSocket part on port 5003. The worker is in `rpc_worker.py` on port 5002, and it does the actual work for `text_report` and `csv_summary`. To test everything, I wrote a command-line client in `client.py`. Both the server and the client share some helper functions in `protocol.py` for framing JSON messages and reading files in chunks. Finally, `monitor.html` is the browser page for the bonus part.

## How to run it

You only need Python 3 and Flask (`pip install flask`). The rest of the code just uses the standard Python library, so you do not need to install anything else.

To run the whole thing, open three terminals in the project folder. In the first terminal, start the worker with `python rpc_worker.py`. In the second terminal, start the server with `python api_server.py`. Once both of them are up, you can use the third terminal to run the client.

For example, you can list the operations with `python client.py --list`. To process a text file, run `python client.py --op text_report --file ornek.txt`. For a CSV file, run `python client.py --op csv_summary --file ornek_utf8.csv`. If you want to see the browser monitor, just open `monitor.html` after starting the server.

## API routes

The Flask server has five routes. `GET /api/operations` shows which operations are supported. `POST /api/jobs` creates a new job and gives back a job ID. `GET /api/jobs/<job_id>` lets you check the current status of a job. `POST /api/jobs/<job_id>/run` tells the worker to start processing the uploaded file. When the job is finished, `GET /api/jobs/<job_id>/result` returns the JSON report.

## Test notes (T01 to T08)

I ran all the tests and put the screenshots in the zip archive.

In `T01.png`, I listed the operations and created a new job, which started in the `WAITING_FOR_UPLOAD` state. In `T02.png`, I uploaded `ornek.txt` over TCP, verified the SHA-256 hash, ran the job, and waited until it reached `COMPLETED`. In `T03.png`, I ran both `text_report` and `csv_summary` so you can see the worker and server logs working together. In `T04.png`, I printed the downloaded `csv_summary.json` file to make sure the numbers matched the API output.

For `T05.png`, I sent a bunch of bad requests like a wrong operation name, a fake job ID, a bad file extension, broken JSON, a file over 10 MiB, a wrong hash, and running a job before uploading. The server caught all of them and stayed up. For `T06.png`, I ran two clients at the exact same time, and both of them finished with their own job IDs and reports. For `T07.png`, I cut the TCP connection in the middle of an upload. The server deleted the half-written file, kept the job in `WAITING_FOR_UPLOAD`, wrote the disconnect to `data/server.log`, and kept running. Last, in `T08.png`, I opened `monitor.html` and ran two jobs to show the counters and event feed updating over port 5003.
