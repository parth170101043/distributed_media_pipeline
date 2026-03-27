package com.example.gateway.dto;

import java.time.OffsetDateTime;
import java.util.UUID;

public record JobStatusResponse(
        UUID jobId,
        String status,
        String type,
        String inputBucket,
        String inputObjectKey,
        Integer attemptsUsed,
        Integer currentAttemptNo,
        OffsetDateTime availableAt,
        OffsetDateTime createdAt,
        OffsetDateTime updatedAt
) {
}