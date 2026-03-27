package com.example.gateway.config;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RabbitMqConfig {

    @Value("${media.queue.overlay.queue}")
    private String overlayQueueName;

    @Value("${media.queue.overlay.exchange}")
    private String overlayExchangeName;

    @Value("${media.queue.overlay.routing-key}")
    private String overlayRoutingKey;

    @Bean
    public Queue overlayQueue() {
        return new Queue(overlayQueueName, true);
    }

    @Bean
    public DirectExchange overlayExchange() {
        return new DirectExchange(overlayExchangeName, true, false);
    }

    @Bean
    public Binding overlayBinding() {
        return BindingBuilder
                .bind(overlayQueue())
                .to(overlayExchange())
                .with(overlayRoutingKey);
    }

    @Bean
    public Jackson2JsonMessageConverter jackson2JsonMessageConverter() {
        return new Jackson2JsonMessageConverter();
    }
}