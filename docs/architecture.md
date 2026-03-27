# System Architecture: Distributed Media Pipeline

This document outlines the high-level architecture and data flow for the media processing system.

## 1. System Flowchart

```mermaid
flowchart LR
    C[Client / Demo Caller] -->|Submit Job / Check Status| G[API Gateway]

    G -->|Store job metadata| P[(PostgreSQL)]
    G -->|Publish job message| R[[RabbitMQ]]
    G -->|Generate signed upload/download URLs| M[(MinIO)]

    W1[Overlay Worker] -->|Consume overlay jobs| R
    W2[Transcode Worker] -->|Consume transcode jobs| R
    W3[Extract Worker] -->|Consume extract jobs| R

    W1 -->|Read/Write files| M
    W2 -->|Read/Write files| M
    W3 -->|Read/Write files| M

    W1 -->|Update job status / attempt / heartbeat| P
    W2 -->|Update job status / attempt / heartbeat| P
    W3 -->|Update job status / attempt / heartbeat| P

    RS[Recovery Service] -->|Scan running jobs / expired leases| P
    RS -->|Requeue retryable jobs| R

    G -->|Read job status/result| P
    G -->|Return output URL| C