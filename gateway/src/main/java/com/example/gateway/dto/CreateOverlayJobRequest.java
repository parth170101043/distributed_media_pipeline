package com.example.gateway.dto;

public class CreateOverlayJobRequest {

    private String inputBucket;
    private String inputObjectKey;
    private String subtitleObjectKey;

    public String getInputBucket() {
        return inputBucket;
    }

    public void setInputBucket(String inputBucket) {
        this.inputBucket = inputBucket;
    }

    public String getInputObjectKey() {
        return inputObjectKey;
    }

    public void setInputObjectKey(String inputObjectKey) {
        this.inputObjectKey = inputObjectKey;
    }

    public String getSubtitleObjectKey() {
        return subtitleObjectKey;
    }

    public void setSubtitleObjectKey(String subtitleObjectKey) {
        this.subtitleObjectKey = subtitleObjectKey;
    }
}