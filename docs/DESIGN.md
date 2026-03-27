# DESIGN.md

# Distributed Media Pipeline — Design Document

## 1. Objective

The goal of this system is to build a distributed media processing engine that can coordinate a pool of worker nodes to execute `ffmpeg` jobs asynchronously.

The system supports three job types:

- `OVERLAY` — burn an `.srt` subtitle file into a video
- `TRANSCODE` — downscale a video to `480p`
- `EXTRACT` — extract audio from a video and encode it as `mp3`

The design emphasizes:
- asynchronous execution
- horizontal worker scaling
- shared object storage for media files
- durable job tracking
- clear recovery and operational strategy

---

## 2. High-Level Architecture

The system is composed of five main components:

### API Gateway
A Spring Boot service that acts as the control plane.

Responsibilities:
- accept job submission requests
- validate request payloads
- persist job metadata in PostgreSQL
- publish job IDs to RabbitMQ after DB commit
- expose job status APIs

### Worker Pool
A set of Python worker nodes that act as the execution plane.

Responsibilities:
- consume queued jobs from RabbitMQ
- claim work in PostgreSQL
- download media inputs from MinIO
- execute `ffmpeg`
- upload outputs back to MinIO
- update final status in PostgreSQL

### PostgreSQL
The source of truth for job state.

Responsibilities:
- persist jobs and lifecycle metadata
- coordinate ownership through job claiming
- store retry metadata, timestamps, errors, and output location

### RabbitMQ
The asynchronous dispatch layer.

Responsibilities:
- decouple request submission from execution
- buffer load between gateway and workers
- distribute work across worker nodes

### MinIO
The shared object store.

Responsibilities:
- store input videos
- store subtitle files
- store generated outputs
- provide a shared data layer accessible by all nodes

---

## 3. Why This Architecture

The main design choice was to separate the system into a **control plane** and an **execution plane**.

The API Gateway is intentionally lightweight. It does not process videos. Its job is to accept requests, create durable job records, and dispatch work asynchronously.

Workers are responsible only for execution. They are stateless with respect to job history and can scale horizontally.

This split gives the following benefits:
- the API remains responsive even for long-running jobs
- workers can scale independently
- job state survives worker restarts because it is stored in PostgreSQL
- media files do not need to pass through the API Gateway

---

## 4. Core Processing Flow

## 4.1 Input Handling

The current implementation uses manual upload of input files to MinIO for demo purposes.

Example object layout:

- `input/demo.mp4`
- `subtitles/demo.srt`

The job request only references object keys. The actual file bytes are read later by workers from MinIO.

This design avoids sending large video payloads through the API Gateway.

---

## 4.2 Job Submission Flow

For any job type, the submission flow is:

1. Client sends a request to the API Gateway
2. Gateway creates a new job row in PostgreSQL with status `PENDING`
3. After the DB transaction commits, the gateway publishes the `jobId` to RabbitMQ
4. Gateway returns immediately with `jobId` and `PENDING`

This "publish after commit" behavior is important. It prevents a race condition where a worker could consume a message before the corresponding DB row is visible.

---

## 4.3 Worker Execution Flow

1. Worker consumes a message from RabbitMQ
2. Worker attempts to claim the job in PostgreSQL
3. If successful, worker marks the job `RUNNING`
4. Worker fetches job details from PostgreSQL
5. Worker downloads input files from MinIO into temporary local storage
6. Worker executes the correct `ffmpeg` command based on job type
7. Worker uploads the output file back to MinIO
8. Worker updates the job to `SUCCEEDED`
9. If any step fails, worker updates the job to `FAILED`

---

## 5. Job Model and State Management

PostgreSQL is the source of truth for job state.

Important fields in the job table include:
- `id`
- `type`
- `status`
- `input_bucket`
- `input_object_key`
- `output_bucket`
- `output_object_key`
- `parameters`
- `attempts_used`
- `current_attempt_no`
- `available_at`
- `claimed_by_worker`
- `lease_expires_at`
- `last_heartbeat_at`
- `error_code`
- `error_message`
- `created_at`
- `updated_at`
- `completed_at`

### Status Values

The current model uses statuses like:
- `PENDING`
- `RUNNING`
- `RETRY_PENDING`
- `SUCCEEDED`
- `FAILED`
- `CANCELED`

### Why DB-Centric State Matters

RabbitMQ is used for dispatch, but not as the source of truth.

This is important because:
- queues only know about messages, not lifecycle
- workers may crash mid-execution
- job state must survive restarts
- recovery logic requires durable metadata

The database is therefore the authoritative location for:
- whether a job exists
- whether it is claimable
- which worker owns it
- whether it completed or failed
- where output is stored

---

## 6. Worker Pool Design

A single generic worker image is used for all job types.

Each worker:
- consumes from the same queue
- claims jobs independently
- dispatches execution internally based on job type

This was chosen because all three supported tasks are media operations using `ffmpeg`, with a very similar execution pattern:
- download input
- execute ffmpeg
- upload output
- update state

### Why One Worker Type Was Chosen

This keeps the first version simple:
- one codebase
- one deployment model
- one queue
- one set of operational concerns

The worker internally branches by job type:
- overlay handler
- transcode handler
- extract handler

### Future Evolution

At larger scale, this can evolve into:
- separate queues per job type
- separate worker pools per job type
- independent autoscaling
- stronger workload isolation

---

## 7. Competing Consumers and Elastic Orchestration

The system uses the competing-consumer model.

Multiple workers can listen to the same RabbitMQ queue. When a message arrives:
- RabbitMQ delivers it to one available worker
- that worker attempts to claim the job in PostgreSQL
- other workers do not process the same job because only one claim succeeds

This means workers do not need to be statically registered with the gateway.

### How Workers Join and Leave

Workers can join or leave dynamically because:
- the gateway only knows RabbitMQ
- workers independently attach to the queue
- PostgreSQL claim logic prevents duplicate work

This makes the worker pool elastic without any central service registry.

---

## 8. Job Claiming Strategy

Claiming is done in PostgreSQL, not in memory.

A worker updates a job row from `PENDING` to `RUNNING` only if:
- the job is still `PENDING`
- `available_at` is eligible
- no active lease exists

This ensures that:
- only one worker owns a job at a time
- duplicate queue deliveries do not create duplicate processing
- stale or already-claimed jobs are not reprocessed

This design is especially useful in distributed systems where network retries and duplicate delivery are possible.

---

## 9. Media Storage Strategy

MinIO is used as shared object storage.

### Why MinIO

Workers and the gateway run in separate containers and may scale independently. A shared local filesystem would not be sufficient. Object storage solves this by providing:
- shared access across all nodes
- durability
- simple object-key-based addressing
- future compatibility with S3-style storage

### Data Layout

A simple object layout is used:

- `input/...`
- `subtitles/...`
- `overlay/...`
- `transcode/...`
- `extract/...`

Outputs are stored under folders named by job type.

Output file names are derived from:
- original input name
- timestamp
- job ID

This avoids collisions and makes artifacts easier to inspect.

Example:
- `overlay/demo_20260327T190001Z_<jobId>.mp4`
- `transcode/demo_20260327T190001Z_<jobId>.mp4`
- `extract/demo_20260327T190001Z_<jobId>.mp3`

---

## 10. FFmpeg Execution Strategy

Each job type maps to a different `ffmpeg` command.

### Overlay
Burn subtitles directly into video using the `.srt` file.

### Transcode
Downscale video to `480p`, keeping a playable output format.

### Extract
Drop the video stream and encode audio as `mp3`.

The worker uses temporary local files for execution. This is necessary because `ffmpeg` operates on local filesystem paths more reliably than remote object streams in this setup.

### Why Temporary Local Files

Workers download objects from MinIO into a temporary directory such as `/tmp/...`.

This provides:
- simple `ffmpeg` invocation
- clean isolation per job
- automatic cleanup after processing

---

## 11. Current Failure Handling

The system currently supports terminal failure handling.

If a worker fails during execution, it:
- catches the exception
- updates the job to `FAILED`
- stores an `error_code`
- stores an `error_message`

This gives users and operators visibility into failure causes.

### Examples of Failure Cases
- input file missing in MinIO
- subtitle file missing
- invalid ffmpeg arguments
- upload to MinIO fails
- unsupported job type

### Current Limitation
The current version records failure correctly, but does not yet implement full automatic retry recovery.

That is acceptable for the first working version, but production recovery would need to go further.

---

## 12. Recovery and Crash Resilience

The design already contains the foundations for recovery:
- `claimed_by_worker`
- `lease_expires_at`
- `last_heartbeat_at`
- `attempts_used`
- `max_attempts`
- `RETRY_PENDING`

### Intended Recovery Model

If a worker crashes mid-job:
1. the lease eventually expires
2. a recovery process identifies the stale `RUNNING` job
3. the job is moved to `RETRY_PENDING`
4. `available_at` is set to a future retry time
5. the job is requeued
6. another worker can pick it up

### Why Lease-Based Recovery
This allows the system to recover without manual intervention.

A lease is preferred over in-memory ownership because:
- worker memory disappears on crash
- DB state survives restarts
- lease expiry provides deterministic recovery logic

### Recommended Production Enhancements
- periodic heartbeats from workers
- stale lease scanning
- exponential retry backoff
- dead-letter queue for poison jobs
- explicit recovery scheduler service

---

## 13. Client Waiting and Output Retrieval Strategy

The client does not maintain an open processing connection.

Instead:
1. client submits a job
2. gateway returns `jobId`
3. client polls `GET /jobs/{jobId}`
4. when status becomes `SUCCEEDED`, the client uses returned output location to fetch the result

This polling model is simple and reliable for a demo and is sufficient for the assignment.

### Why Polling Was Chosen
- simple to implement
- easy to demo with curl
- avoids long-held HTTP connections
- no websocket infrastructure required

A production version could later add:
- webhooks
- websocket updates
- server-sent events
- presigned output download URLs

---

## 14. Scaling Strategy

The current design works well for small to moderate load.

At high scale, the architecture should evolve.

### Scaling from 10 jobs/hour to 10,000 jobs/hour

Key changes would include:

### Separate queues by job type
Today, one queue is enough.
At higher scale, separate queues would allow:
- workload isolation
- independent scaling
- better prioritization

### Dedicated worker pools
Transcode jobs are heavier than extract jobs.
Dedicated worker pools would prevent CPU-heavy work from starving lighter workloads.

### Autoscaling
Worker count can be scaled based on:
- queue depth
- job age
- average processing latency
- CPU and memory utilization

### Stronger publish guarantees
The current design publishes after commit.
At very high scale, the outbox pattern would be stronger and safer.

### Better database strategies
- indexing for queue and status scans
- history archival
- table partitioning
- dedicated recovery scanners

### Object storage and delivery optimization
- S3-compatible object storage at larger scale
- lifecycle policies for old outputs
- presigned URLs for direct output access
- CDN if public distribution is needed

---

## 15. Trade-offs

### Trade-off 1: One worker type vs specialized workers
We chose one generic worker for simplicity.
This makes the system easier to build and debug.
The trade-off is that heavy job types may eventually compete with lighter ones.

### Trade-off 2: Manual upload vs upload API
The current system uses manual MinIO upload for simplicity.
This keeps the focus on distributed processing.
The trade-off is that client-side ingestion is not fully automated yet.

### Trade-off 3: Polling vs push-based completion
Polling is simpler and good for demos.
The trade-off is that it is less efficient than push-based notifications.

### Trade-off 4: Terminal failure vs automatic retry
The current design records failures clearly.
The trade-off is that automatic recovery still needs to be implemented for production-grade resilience.

---

## 16. Future Evolution Toward Agentic Orchestration

Today the API receives explicit commands like:
- overlay this video
- transcode this video
- extract this video

In the future, the system can evolve to accept natural-language requests such as:

> "Trim this video from 10 to 30 seconds and then burn subtitles on top."

### Future Direction

A planning layer would sit above the current API Gateway.

That layer would:
1. parse user intent
2. translate it into a media workflow
3. break the workflow into atomic internal jobs
4. schedule jobs in dependency order
5. pass intermediate outputs from one step to another

Example:
- `TRIM`
- `OVERLAY`
- `EXTRACT`

This would effectively turn the system into a workflow orchestration engine where workers remain task executors and orchestration stays in the control plane.

This is a natural evolution because the current design already has:
- explicit job records
- decoupled execution
- durable outputs in object storage
- asynchronous worker pools

---

## 17. Summary

This system uses a clean distributed architecture for asynchronous media processing:

- Spring Boot API Gateway as control plane
- Python workers as execution plane
- PostgreSQL as source of truth
- RabbitMQ as dispatch layer
- MinIO as shared object storage

The design prioritizes:
- simplicity
- horizontal scalability
- clear separation of concerns
- durable state
- practical local execution through Docker Compose

The current implementation provides a strong foundation for:
- distributed worker orchestration
- scalable media processing
- future retry/recovery improvements
- future workflow-based agentic orchestration