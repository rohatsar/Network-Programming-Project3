# CEN437 Project 3 - Remote File Processing

Name: Rohat Sarigul  
Student ID: 2022556051  

## About

In this project, I built a small file processing system using Python. The client creates a job over HTTP, sends the file via TCP, and waits for the worker to finish. After processing, the client downloads the JSON report. I also added a simple WebSocket page to watch jobs live.

## Files

- `api_server.py`: Runs the Flask REST API on port 5000, TCP file server on port 5001, and WebSocket server on port 5003.
- `rpc_worker.py`: Listens on port 5002 and runs `text_report` or `csv_summary` on uploaded files.
- `client.py`: Command-line tool to test the whole flow from start to finish.
- `protocol.py`: Helper functions for 4-byte length-prefixed JSON messages and file streaming.
- `monitor.html`: Simple web page that connects to port 5003 and shows live job logs.

## Setup

You need Python 3 and Flask:

```bash
pip install flask
Everything else uses the built-in Python libraries.

Running the Project
Open 3 terminals in the project folder.

First, start the worker:

Bash
python rpc_worker.py
Next, start the main server:

Bash
python api_server.py
Then run the client:

Bash
python client.py --list
python client.py --op text_report --file ornek.txt
python client.py --op csv_summary --file ornek_utf8.csv
If you want to see the live monitor, just open monitor.html in your browser while the server is running.

Endpoints
GET /api/operations - lists available operations

POST /api/jobs - creates a new job

GET /api/jobs/<job_id> - checks job status

POST /api/jobs/<job_id>/run - tells the worker to process the file

GET /api/jobs/<job_id>/result - returns the finished JSON result

Tests (T01 - T08)
Screenshots for all tests are in the zip file:

T01.png: Listed operations and created a job (WAITING_FOR_UPLOAD).

T02.png: Uploaded ornek.txt over TCP, checked SHA-256, ran the job, and waited until COMPLETED.

T03.png: Ran both text_report and csv_summary and checked the worker and server terminals.

T04.png: Opened the downloaded csv_summary.json file to verify its content.

T05.png: Sent invalid requests (bad operation, missing job, wrong extension, bad JSON, >10 MiB file, wrong hash, run before upload). The server returned errors and did not crash.

T06.png: Started two clients at the same time. Both finished with their own job IDs and downloaded the right reports.

T07.png: Closed the TCP connection mid-upload. The partial file was deleted, the job stayed WAITING_FOR_UPLOAD, and the disconnect was saved in data/server.log.

T08.png: Opened monitor.html and ran two jobs. The counters and live event list updated in real time over port 5003.
