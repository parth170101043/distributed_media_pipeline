package com.example.gateway.service;

import com.example.gateway.dto.CreateJobResponse;
import com.example.gateway.dto.CreateOverlayJobRequest;
import com.example.gateway.dto.JobStatusResponse;
import com.example.gateway.dto.CreateMediaJobRequest;
import com.example.gateway.entity.JobEntity;
import com.example.gateway.model.JobStatus;
import com.example.gateway.model.JobType;
import com.example.gateway.repository.JobRepository;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;
import org.springframework.web.server.ResponseStatusException;

import java.time.OffsetDateTime;
import java.util.Map;
import java.util.UUID;

@Service
public class JobService {

    private final JobRepository jobRepository;
    private final JobQueuePublisher jobQueuePublisher;

    public JobService(JobRepository jobRepository,
                      JobQueuePublisher jobQueuePublisher) {
        this.jobRepository = jobRepository;
        this.jobQueuePublisher = jobQueuePublisher;
    }

    @Transactional
    public CreateJobResponse createOverlayJob(CreateOverlayJobRequest request) {
        return createJob(
                request.getInputBucket(),
                request.getInputObjectKey(),
                JobType.OVERLAY,
                Map.of("subtitleObjectKey", request.getSubtitleObjectKey())
        );
    }


    @Transactional
    public CreateJobResponse createTranscodeJob(CreateMediaJobRequest request) {
        return createJob(
                request.getInputBucket(),
                request.getInputObjectKey(),
                JobType.TRANSCODE,
                Map.of()
        );
    }

    @Transactional
    public CreateJobResponse createExtractJob(CreateMediaJobRequest request) {
        return createJob(
                request.getInputBucket(),
                request.getInputObjectKey(),
                JobType.EXTRACT,
                Map.of()
        );
    }

    private CreateJobResponse createJob(String inputBucket,
                                        String inputObjectKey,
                                        JobType jobType,
                                        Map<String, Object> parameters) {
        OffsetDateTime now = OffsetDateTime.now();

        JobEntity job = new JobEntity();
        job.setId(UUID.randomUUID());
        job.setType(jobType);
        job.setStatus(JobStatus.PENDING);
        job.setInputBucket(inputBucket);
        job.setInputObjectKey(inputObjectKey);
        job.setOutputBucket(null);
        job.setOutputObjectKey(null);
        job.setErrorCode(null);
        job.setErrorMessage(null);
        job.setMaxAttempts(3);
        job.setAttemptsUsed(0);
        job.setCurrentAttemptNo(0);
        job.setAvailableAt(now);
        job.setClaimedByWorker(null);
        job.setLeaseExpiresAt(null);
        job.setLastHeartbeatAt(null);
        job.setPriority((short) 0);
        job.setIdempotencyKey(null);
        job.setTraceId(null);
        job.setSubmittedBy("api");
        job.setCreatedAt(now);
        job.setUpdatedAt(now);
        job.setCompletedAt(null);
        job.setVersion(0L);
        job.setParameters(parameters);
        job.setResultMetadata(null);

        JobEntity saved = jobRepository.save(job);
        UUID jobId = saved.getId();

        TransactionSynchronizationManager.registerSynchronization(new TransactionSynchronization() {
            @Override
            public void afterCommit() {
                jobQueuePublisher.publishOverlayJob(jobId);
            }
        });

        return new CreateJobResponse(jobId, saved.getStatus().name());
    }

    @Transactional(readOnly = true)
    public JobStatusResponse getJob(UUID jobId) {
        JobEntity job = jobRepository.findById(jobId)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Job not found"));

        return new JobStatusResponse(
                job.getId(),
                job.getStatus().name(),
                job.getType().name(),
                job.getInputBucket(),
                job.getInputObjectKey(),
                job.getAttemptsUsed(),
                job.getCurrentAttemptNo(),
                job.getAvailableAt(),
                job.getCreatedAt(),
                job.getUpdatedAt()
        );
    }
}