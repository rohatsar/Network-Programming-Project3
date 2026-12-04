# Remote File Processing System (Project 03)

This project is a file processing system that I developed using Python. It consists of a Flask API, a TCP server and a separate worker. There is also a console client for sending files and a small web page where I can follow the jobs.

I mainly built this project to understand how different parts of a system communicate with each other.

## Requirements

Python 3 is required. The only external library used in this project is Flask.

To install it, run:

```bash
pip install flask
```

Other modules are included with Python, such as `socket`, `threading`, `hashlib`, `json`, `struct`, `base64`, `datetime` and `os`.

## Project Files

Here is a short explanation of the files:

- `api_server.py`: The main server. It handles API requests, file transfers and WebSocket connections. It also keeps track of jobs and writes events to the log file.
- `rpc_worker.py`: Receives jobs from the main server and processes the uploaded files. It supports `text_report` and `csv_summary`.
- `client.py`: I use this file to communicate with the server. It can create jobs, upload files, start processing and download the results.
- `protocol.py`: Contains the functions used for sending and receiving JSON messages and file data over TCP.
- `monitor.html`: A simple web page that shows job information and server logs.
- `data/server.log`: Stores server events and errors.

## Running the Project

The project uses different ports for its services, so I start the files in separate terminals.

**1. Start the worker**

```bash
python rpc_worker.py
```

The worker listens on port 5002.

**2. Start the main server**

```bash
python api_server.py
```

This starts the API on port 5000, the TCP file server on port 5001 and the WebSocket service on port 5003.

**3. Open the monitoring page**

Open `monitor.html` in a browser. It connects to the WebSocket server at:

```text
ws://127.0.0.1:5003
```

**4. Run the client**

Open another terminal and use one of these commands:

```bash
python client.py --list
```

Lists the available operations.

```bash
python client.py --op text_report --file ornek.txt
```

Runs the text processing operation.

```bash
python client.py --op csv_summary --file ornek_utf8.csv
```

Runs the CSV processing operation.

## API Endpoints

The API has five endpoints:

- `GET /api/operations`: Returns the available operations and their supported file types.
- `POST /api/jobs`: Creates a new job. Its initial status is `WAITING_FOR_UPLOAD`.
- `GET /api/jobs/<job_id>`: Returns the current status of a job.
- `POST /api/jobs/<job_id>/run`: Sends the job to the worker for processing.
- `GET /api/jobs/<job_id>/result`: Returns the generated JSON report after processing is complete.

## File Handling and Security

There are a few restrictions when uploading files:

- `text_report` accepts only `.txt` files.
- `csv_summary` accepts only `.csv` files.
- The maximum file size is 10 MiB.
- SHA-256 is used to check uploaded and downloaded files.

A job cannot start before its file has been uploaded. If someone tries to run it early, the API returns HTTP 409.

I also handled interrupted uploads. If the client disconnects before the upload finishes, the server removes the incomplete file. The job remains in `WAITING_FOR_UPLOAD`, so it can be uploaded again.

## Communication Protocol

For TCP communication, I used a simple length-prefixed protocol.

Each message starts with a 4-byte length field, followed by a UTF-8 encoded JSON object. During file transfers, the actual file data comes after the JSON header.

The monitoring page uses a WebSocket connection. The server sends JSON messages to the browser whenever job information changes. This allows me to see the status and log updates without refreshing the page.

## Logging

The server writes its events to `data/server.log`.

Each log entry contains the date, time, server information and related job ID.

The log includes events such as:

- Server startup
- Job creation
- File uploads and downloads
- Processing errors
- Interrupted connections

This makes it easier to check what happened when something goes wrong.

## Tests and Results

I tested the system with different situations. The screenshots below show the results.

- **T01:** I checked the available operations using `GET /api/operations`. Then I created a new job and checked that its status was `WAITING_FOR_UPLOAD`.
- **T02:** I uploaded `ornek.txt` through TCP. The job status changed to `READY`. After starting the job, I waited for it to reach `COMPLETED` and retrieved the result.
- **T03:** I tested both `text_report` and `csv_summary`. The screenshot shows the worker, server and client running at the same time.
- **T04:** I opened the generated `csv_summary.json` file from the downloads folder and compared it with the API response.
- **T05:** I tried several invalid requests, including an unsupported operation, a non-existing job, an incorrect file type, invalid JSON, a file larger than 10 MiB, an incorrect hash and running a job before uploading a file. The server handled these cases without crashing.
- **T06:** I opened two clients at the same time. Both created separate jobs and received their own results.
- **T07:** I interrupted a file upload before it finished. The server deleted the incomplete file, kept the job in `WAITING_FOR_UPLOAD` and recorded the event in the log.
- **T08:** I tested the WebSocket monitoring page. Job numbers, statuses and logs were updated on the page while two jobs were running.

Overall, I was able to test the main functions of the system, including file transfers, job processing, error handling and live monitoring.
