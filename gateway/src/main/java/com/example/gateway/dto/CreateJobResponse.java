package com.example.gateway.dto;

import java.util.UUID;

public class CreateJobResponse {

    private UUID jobId;
    private String status;

    public CreateJobResponse(UUID jobId, String status) {
        this.jobId = jobId;
        this.status = status;
    }

    public UUID getJobId() {
        return jobId;
    }

    public String getStatus() {
        return status;
    }
}