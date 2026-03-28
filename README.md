# Distributed Media Pipeline

A distributed media processing system that coordinates a pool of worker nodes to execute `ffmpeg`-based jobs.

-----

## 🚀 Getting Started

### 1\. Prerequisites

Ensure you have the following installed:

  * **Docker & Docker Compose**
  * **Java 17+ & Maven** (for Gateway)
  * **Python 3.11+** (for Workers)

### 2\. Start the Stack (`up.sh`)

Use the helper script to spin up the infrastructure and services. You can optionally specify the number of worker instances.

```bash

chmod +x ./scripts/up.sh
# Start with 1 worker (default)
./scripts/up.sh

# Start with 3 workers
./scripts/up.sh 3
```

### 3\. Stop the Stack (`down.sh`)

To stop all services and remove volumes (this will clear MinIO and the Database):

```bash
chmod +x ./scripts/down.sh

./scripts/down.sh
```

-----

## ☁️ MinIO Configuration

The system uses MinIO for object storage. You must upload your files to the **`media-files`** bucket before running jobs.

| Attribute | Value |
| :--- | :--- |
| **Console URL** | [http://localhost:9001](https://www.google.com/search?q=http://localhost:9001) |
| **API Port** | `9000` |
| **Username** | `minioadmin` |
| **Password** | `minioadmin` |

### Expected Object Layout
Need to create a bucket first, name `media-files`.

Upload your files into these specific folders within the `media-files` bucket:

  * `input/` — Put your `.mp4` files here.
  * `subtitles/` — Put your `.srt` files here.

**Example paths:**

  * `input/demo.mp4`
  * `subtitles/demo.srt`
----
## Output 

Output videos can be found in MinIO
For Overlay   Tasks: Outputs will be in `media-files` bucket, overlay folder.
For Transcode Tasks: Outputs will be in `media-files` bucket, Transcode folder.
For Extract   Tasks: Outputs will be in `media-files` bucket, Extract folder.

Naming: {job_type_lower}/{input_stem}_{timestamp}_{job_id}.mp4/mp3

-----

## 🧪 Testing & Execution

### Automated Bulk Test

A helper script is provided to submit 12 jobs at once (4 Overlay, 4 Transcode, 4 Extract) for the demo files.

```bash
chmod +x ./scripts/test_pipeline.sh

./scripts/test_pipeline.sh
```

### Manual API Commands

You can manually trigger jobs using `curl`:

**Overlay (Subtitles)**

```bash
curl -X POST http://localhost:8080/jobs/overlay \
  -H "Content-Type: application/json" \
  -d '{
    "inputBucket": "media-files",
    "inputObjectKey": "input/calcutta_cowboy.mp4",
    "subtitleObjectKey": "subtitles/calcutta_cowboy.srt"
  }'
```

**Transcode (480p)**

```bash
curl -X POST http://localhost:8080/jobs/transcode \
  -H "Content-Type: application/json" \
  -d '{"inputBucket": "media-files", "inputObjectKey": "input/demo.mp4"}'
```

**Extract (Audio to MP3)**

```bash
curl -X POST http://localhost:8080/jobs/extract \
  -H "Content-Type: application/json" \
  -d '{"inputBucket": "media-files", "inputObjectKey": "input/demo.mp4"}'
```

-----

## 🛠 Architecture & Monitoring

The system consists of a **Spring Boot Gateway**, **Python Workers**, **RabbitMQ**, **PostgreSQL**, and **MinIO**.

### Monitoring Tools

  * **RabbitMQ Management:** [http://localhost:15672](https://www.google.com/search?q=http://localhost:15672) (guest/guest)
  * **API Gateway:** [http://localhost:8080](https://www.google.com/search?q=http://localhost:8080)
  * **Worker Logs:** `docker compose -f infra/docker/docker-compose.yml logs -f worker`

### Database Verification

You can check job progress directly in PostgreSQL:

```sql
SELECT id, type, status, claimed_by_worker, error_message 
FROM jobs 
ORDER BY created_at DESC;
```

-----
