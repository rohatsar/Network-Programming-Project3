# Remote File Processing System (Project 03)

I made this project with Python. It is a small file processing system. It has a Flask API, a TCP server and a worker. I also added a console client and a web page for monitoring jobs.

The main goal was to make file processing work between different programs.

## Requirements

You need Python 3 and Flask.

Install Flask with this command:

```bash
pip install flask
```

I did not use any other external libraries. The other modules come with Python.

Some examples are `socket`, `threading`, `hashlib`, `json`, `struct`, `base64`, `datetime` and `os`.

## Project Files

The project has six main files and folders.

- `api_server.py`: This is the main server. It runs the API on port 5000. It also handles file transfers on port 5001 and WebSocket connections on port 5003. Job information and logs are stored here.
- `rpc_worker.py`: The worker runs on port 5002. It gets jobs from the main server. It can process text and CSV files.
- `client.py`: I use this file to test the system. It creates jobs and uploads files. It also starts jobs and downloads the results.
- `protocol.py`: This file has helper functions for TCP communication. It handles JSON messages and file data.
- `monitor.html`: This is the monitoring page. It shows job information and logs in the browser.
- `data/server.log`: The server writes its logs to this file.

## How to Run

You need three separate terminals.

**1. Start the worker**

```bash
python rpc_worker.py
```

The worker listens on port 5002.

**2. Start the main server**

```bash
python api_server.py
```

The main server opens three ports:

- 5000 for the API
- 5001 for TCP file transfers
- 5003 for WebSocket connections

**3. Open the monitoring page**

Open `monitor.html` in your browser.

The page connects to this address:

```text
ws://127.0.0.1:5003
```

You can watch the jobs from this page.

**4. Run the client**

Open another terminal.

To see the available operations:

```bash
python client.py --list
```

To process a text file:

```bash
python client.py --op text_report --file ornek.txt
```

To process a CSV file:

```bash
python client.py --op csv_summary --file ornek_utf8.csv
```

The client sends the file to the server. Then it starts the job and waits for the result.

## API Endpoints

The API has five endpoints.

- `GET /api/operations`: Shows the available operations and file types.
- `POST /api/jobs`: Creates a new job. Its first status is `WAITING_FOR_UPLOAD`.
- `GET /api/jobs/<job_id>`: Shows the current status of a job.
- `POST /api/jobs/<job_id>/run`: Starts the job through the worker.
- `GET /api/jobs/<job_id>/result`: Returns the JSON result after the job is completed.

## File Rules

There are some rules for file uploads.

- `text_report` only accepts `.txt` files.
- `csv_summary` only accepts `.csv` files.
- The maximum file size is 10 MiB.
- SHA-256 is used to check file integrity during uploads and downloads.

A job cannot start before its file is uploaded. If I try to start it early, the server returns HTTP 409.

I also tested interrupted uploads. For example, the client can disconnect before sending the whole file. In this case, the server deletes the incomplete file. The job stays in `WAITING_FOR_UPLOAD`.

## TCP and WebSocket Communication

TCP messages start with a 4-byte length value.

The JSON data comes after this value. It uses UTF-8 encoding.

File transfers work in a similar way. The server first receives the JSON header. The file bytes come after it.

The monitoring page uses WebSocket. The server sends job updates as JSON messages. The page displays these updates without a manual refresh.

## Log File

The server saves its events in `data/server.log`.

Each line contains the date, time, server name and job ID.

The file includes different events:

- Server startup
- New job creation
- File uploads
- File downloads
- Errors
- Interrupted connections

I can check this file when I need to find a problem.

## Tests

I tested the project with different files and requests. Here are the screenshots from my tests.

- **T01:** I checked the available operations with `GET /api/operations`. Then I created a new job. Its status was `WAITING_FOR_UPLOAD`.
- **T02:** I uploaded `ornek.txt` over TCP. The status changed to `READY`. Then I started the job. It reached `COMPLETED`. Finally, I downloaded the result.
- **T03:** I tested both `text_report` and `csv_summary`. The screenshot shows the server, worker and client running together.
- **T04:** I opened `csv_summary.json` in the downloads folder. I compared it with the API result. They were the same.
- **T05:** I tested several invalid requests. I used a wrong operation name and a fake job ID. I also tried an incorrect file type and broken JSON. Other tests included a file larger than 10 MiB and a wrong SHA-256 value. I also tried to start a job before uploading a file. The server handled these requests without crashing.
- **T06:** I opened two clients at the same time. Both created their own jobs. Each client received the correct result.
- **T07:** I stopped an upload before it finished. The server deleted the incomplete file. The job stayed in `WAITING_FOR_UPLOAD`. I also checked the log file.
- **T08:** I tested the WebSocket monitoring page. Two jobs were running at the same time. Their numbers, statuses and logs changed on the page.

## Final Notes

The project worked in my tests. I tested file uploads, downloads and job processing. I also checked error handling and multiple clients.

The monitoring page worked too. It showed job updates while the system was running.
