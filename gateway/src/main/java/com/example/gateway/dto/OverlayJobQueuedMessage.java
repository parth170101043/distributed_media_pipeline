package com.example.gateway.dto;

import java.util.UUID;

public record OverlayJobQueuedMessage(
        UUID jobId,
        String jobType
) {
}