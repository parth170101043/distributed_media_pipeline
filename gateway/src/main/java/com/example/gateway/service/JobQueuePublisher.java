package com.example.gateway.service;

import com.example.gateway.dto.OverlayJobQueuedMessage;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;

import java.util.UUID;

@Service
public class JobQueuePublisher {

    private final RabbitTemplate rabbitTemplate;
    private final String overlayExchange;
    private final String overlayRoutingKey;

    public JobQueuePublisher(
            RabbitTemplate rabbitTemplate,
            @Value("${media.queue.overlay.exchange}") String overlayExchange,
            @Value("${media.queue.overlay.routing-key}") String overlayRoutingKey
    ) {
        this.rabbitTemplate = rabbitTemplate;
        this.overlayExchange = overlayExchange;
        this.overlayRoutingKey = overlayRoutingKey;
    }

    public void publishOverlayJob(UUID jobId) {
        OverlayJobQueuedMessage message =
                new OverlayJobQueuedMessage(jobId, "OVERLAY");

        rabbitTemplate.convertAndSend(
                overlayExchange,
                overlayRoutingKey,
                message
        );
    }
}