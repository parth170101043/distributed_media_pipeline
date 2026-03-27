package com.example.gateway.dto;

public class CreateMediaJobRequest {
    private String inputBucket;
    private String inputObjectKey;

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
}