#!/bin/bash
set -e

API_URL="http://localhost:8080/jobs"
BUCKET="media-files"

echo "🚀 Starting Media Pipeline API Tests..."
echo "⚠️  Make sure all referenced input and subtitle files are already uploaded to MinIO."

echo
echo "--- Queueing Overlay Jobs ---"

curl -X POST "$API_URL/overlay" -H "Content-Type: application/json" \
  -d "{\"inputBucket\": \"$BUCKET\", \"inputObjectKey\": \"input/calcutta_cowboy.mp4\", \"subtitleObjectKey\": \"subtitles/calcutta_cowboy.srt\"}"
echo

curl -X POST "$API_URL/overlay" -H "Content-Type: application/json" \
  -d "{\"inputBucket\": \"$BUCKET\", \"inputObjectKey\": \"input/brand_new_day.mp4\", \"subtitleObjectKey\": \"subtitles/brand_new_day.srt\"}"
echo

curl -X POST "$API_URL/overlay" -H "Content-Type: application/json" \
  -d "{\"inputBucket\": \"$BUCKET\", \"inputObjectKey\": \"input/micheal_scott_1.mp4\", \"subtitleObjectKey\": \"subtitles/micheal_scott_1.srt\"}"
echo

curl -X POST "$API_URL/overlay" -H "Content-Type: application/json" \
  -d "{\"inputBucket\": \"$BUCKET\", \"inputObjectKey\": \"input/micheal_scott_2.mp4\", \"subtitleObjectKey\": \"subtitles/micheal_scott_2_scranton_closing.srt\"}"
echo

echo
echo "--- Queueing Transcode Jobs ---"

curl -X POST "$API_URL/transcode" -H "Content-Type: application/json" \
  -d "{\"inputBucket\": \"$BUCKET\", \"inputObjectKey\": \"input/calcutta_cowboy.mp4\"}"
echo

curl -X POST "$API_URL/transcode" -H "Content-Type: application/json" \
  -d "{\"inputBucket\": \"$BUCKET\", \"inputObjectKey\": \"input/brand_new_day.mp4\"}"
echo

curl -X POST "$API_URL/transcode" -H "Content-Type: application/json" \
  -d "{\"inputBucket\": \"$BUCKET\", \"inputObjectKey\": \"input/micheal_scott_1.mp4\"}"
echo

curl -X POST "$API_URL/transcode" -H "Content-Type: application/json" \
  -d "{\"inputBucket\": \"$BUCKET\", \"inputObjectKey\": \"input/micheal_scott_2.mp4\"}"
echo

echo
echo "--- Queueing Extract Jobs ---"

curl -X POST "$API_URL/extract" -H "Content-Type: application/json" \
  -d "{\"inputBucket\": \"$BUCKET\", \"inputObjectKey\": \"input/calcutta_cowboy.mp4\"}"
echo

curl -X POST "$API_URL/extract" -H "Content-Type: application/json" \
  -d "{\"inputBucket\": \"$BUCKET\", \"inputObjectKey\": \"input/brand_new_day.mp4\"}"
echo

curl -X POST "$API_URL/extract" -H "Content-Type: application/json" \
  -d "{\"inputBucket\": \"$BUCKET\", \"inputObjectKey\": \"input/micheal_scott_1.mp4\"}"
echo

curl -X POST "$API_URL/extract" -H "Content-Type: application/json" \
  -d "{\"inputBucket\": \"$BUCKET\", \"inputObjectKey\": \"input/micheal_scott_2.mp4\"}"
echo

echo
echo "✅ All jobs submitted."