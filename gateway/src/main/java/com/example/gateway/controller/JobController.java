package com.example.gateway.controller;

import com.example.gateway.dto.CreateJobResponse;
import com.example.gateway.dto.CreateOverlayJobRequest;
import com.example.gateway.dto.CreateMediaJobRequest;
import com.example.gateway.dto.JobStatusResponse;
import com.example.gateway.service.JobService;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.util.UUID;

@RestController
@RequestMapping("/jobs")
public class JobController {

    private final JobService jobService;

    public JobController(JobService jobService) {
        this.jobService = jobService;
    }

    @PostMapping("/overlay")
    public CreateJobResponse createOverlayJob(@RequestBody CreateOverlayJobRequest request) {
        return jobService.createOverlayJob(request);
    }

    @GetMapping("/{jobId}")
    public ResponseEntity<JobStatusResponse> getJob(@PathVariable UUID jobId) {
        return ResponseEntity.ok(jobService.getJob(jobId));
    }

    @PostMapping("/transcode")
    public CreateJobResponse createTranscodeJob(@RequestBody CreateMediaJobRequest request) {
        return jobService.createTranscodeJob(request);
    }

    @PostMapping("/extract")
    public CreateJobResponse createExtractJob(@RequestBody CreateMediaJobRequest request) {
        return jobService.createExtractJob(request);
    }
}