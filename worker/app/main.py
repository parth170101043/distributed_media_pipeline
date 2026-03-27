import json
import os
import shlex
import socket
import subprocess
import tempfile
import time
from pathlib import Path

import pika
import psycopg2
from minio import Minio
from pathlib import Path
from psycopg2.extras import RealDictCursor

from datetime import datetime, timezone
from pathlib import Path


RABBITMQ_HOST = os.getenv("RABBITMQ_HOST", "rabbitmq")
RABBITMQ_PORT = int(os.getenv("RABBITMQ_PORT", "5672"))
RABBITMQ_USER = os.getenv("RABBITMQ_USER", "guest")
RABBITMQ_PASSWORD = os.getenv("RABBITMQ_PASSWORD", "guest")
RABBITMQ_QUEUE = os.getenv("RABBITMQ_QUEUE", "media.jobs.overlay.queue")

POSTGRES_HOST = os.getenv("POSTGRES_HOST", "postgres")
POSTGRES_PORT = int(os.getenv("POSTGRES_PORT", "5432"))
POSTGRES_DB = os.getenv("POSTGRES_DB", "media_pipeline")
POSTGRES_USER = os.getenv("POSTGRES_USER", "media_user")
POSTGRES_PASSWORD = os.getenv("POSTGRES_PASSWORD", "media_pass")

MINIO_ENDPOINT = os.getenv("MINIO_ENDPOINT", "minio:9000")
MINIO_ACCESS_KEY = os.getenv("MINIO_ACCESS_KEY", "minioadmin")
MINIO_SECRET_KEY = os.getenv("MINIO_SECRET_KEY", "minioadmin")
MINIO_SECURE = os.getenv("MINIO_SECURE", "false").lower() == "true"

WORKER_ID = os.getenv("WORKER_ID", socket.gethostname())
JOB_LEASE_SECONDS = int(os.getenv("JOB_LEASE_SECONDS", "300"))
OUTPUT_BUCKET = os.getenv("OUTPUT_BUCKET", "media-files")
OUTPUT_PREFIX = os.getenv("OUTPUT_PREFIX", "outputs")


def get_db_connection():
    return psycopg2.connect(
        host=POSTGRES_HOST,
        port=POSTGRES_PORT,
        dbname=POSTGRES_DB,
        user=POSTGRES_USER,
        password=POSTGRES_PASSWORD,
    )


def get_minio_client():
    return Minio(
        MINIO_ENDPOINT,
        access_key=MINIO_ACCESS_KEY,
        secret_key=MINIO_SECRET_KEY,
        secure=MINIO_SECURE,
    )


def claim_job(job_id: str) -> bool:
    sql = """
    UPDATE jobs
    SET status = 'RUNNING',
        claimed_by_worker = %s,
        lease_expires_at = NOW() + (%s * INTERVAL '1 second'),
        attempts_used = attempts_used + 1,
        current_attempt_no = current_attempt_no + 1,
        updated_at = NOW(),
        version = version + 1
    WHERE id = %s
      AND status = 'PENDING'
      AND available_at <= NOW()
      AND (lease_expires_at IS NULL OR lease_expires_at <= NOW())
    RETURNING id
    """

    with get_db_connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(sql, (WORKER_ID, JOB_LEASE_SECONDS, job_id))
            row = cur.fetchone()
            conn.commit()
            return row is not None


def fetch_job_details(job_id: str):
    sql = """
    SELECT
        id,
        type,
        status,
        input_bucket,
        input_object_key,
        parameters
    FROM jobs
    WHERE id = %s
    """

    with get_db_connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(sql, (job_id,))
            row = cur.fetchone()

            if row and isinstance(row.get("parameters"), str):
                row["parameters"] = json.loads(row["parameters"])

            return row


def mark_job_succeeded(job_id: str, output_bucket: str, output_object_key: str):
    sql = """
    UPDATE jobs
    SET status = 'SUCCEEDED',
        output_bucket = %s,
        output_object_key = %s,
        error_code = NULL,
        error_message = NULL,
        completed_at = NOW(),
        updated_at = NOW(),
        lease_expires_at = NULL,
        version = version + 1
    WHERE id = %s
    """

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (output_bucket, output_object_key, job_id))
            conn.commit()


def mark_job_failed(job_id: str, error_code: str, error_message: str):
    sql = """
    UPDATE jobs
    SET status = 'FAILED',
        error_code = %s,
        error_message = %s,
        updated_at = NOW(),
        lease_expires_at = NULL,
        version = version + 1
    WHERE id = %s
    """

    safe_error_message = (error_message or "")[:4000]

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (error_code, safe_error_message, job_id))
            conn.commit()


def download_from_minio(bucket: str, object_key: str, local_path: str):
    client = get_minio_client()
    print(f"[MINIO] Downloading s3://{bucket}/{object_key} -> {local_path}")
    client.fget_object(bucket, object_key, local_path)


def upload_to_minio(bucket: str, object_key: str, local_path: str):
    client = get_minio_client()
    print(f"[MINIO] Uploading {local_path} -> s3://{bucket}/{object_key}")
    client.fput_object(bucket, object_key, local_path)


def run_ffmpeg(input_path: str, subtitle_path: str, output_path: str):
    # Use cwd so subtitles filter can reference a simple local filename.
    working_dir = str(Path(output_path).parent)
    subtitle_file_name = Path(subtitle_path).name
    input_file_name = Path(input_path).name
    output_file_name = Path(output_path).name

    command = [
        "ffmpeg",
        "-y",
        "-i",
        input_file_name,
        "-vf",
        f"subtitles={subtitle_file_name}",
        output_file_name,
    ]

    print(f"[FFMPEG] Running: {' '.join(shlex.quote(part) for part in command)}")

    result = subprocess.run(
        command,
        cwd=working_dir,
        capture_output=True,
        text=True,
        check=False,
    )

    if result.returncode != 0:
        raise RuntimeError(
            f"ffmpeg failed with code {result.returncode}\n"
            f"stdout:\n{result.stdout}\n"
            f"stderr:\n{result.stderr}"
        )

def build_output_object_key(job_type: str, input_object_key: str, job_id: str) -> str:
    input_name = Path(input_object_key).name
    input_stem = Path(input_name).stem

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    job_type_lower = job_type.lower()

    if job_type == "OVERLAY":
        return f"{job_type_lower}/{input_stem}_{timestamp}_{job_id}.mp4"

    if job_type == "TRANSCODE":
        return f"{job_type_lower}/{input_stem}_{timestamp}_{job_id}.mp4"

    if job_type == "EXTRACT":
        return f"{job_type_lower}/{input_stem}_{timestamp}_{job_id}.mp3"

    raise RuntimeError(f"Unsupported job type: {job_type}")


def run_command(command: list[str], working_dir: str):
    print(f"[CMD] Running: {' '.join(shlex.quote(part) for part in command)}")

    result = subprocess.run(
        command,
        cwd=working_dir,
        capture_output=True,
        text=True,
        check=False,
    )

    if result.returncode != 0:
        raise RuntimeError(
            f"command failed with code {result.returncode}\n"
            f"stdout:\n{result.stdout}\n"
            f"stderr:\n{result.stderr}"
        )


def run_overlay_ffmpeg(input_path: str, subtitle_path: str, output_path: str):
    working_dir = str(Path(output_path).parent)

    command = [
        "ffmpeg",
        "-y",
        "-i",
        Path(input_path).name,
        "-vf",
        f"subtitles={Path(subtitle_path).name}",
        Path(output_path).name,
    ]

    run_command(command, working_dir)


def run_transcode_ffmpeg(input_path: str, output_path: str):
    working_dir = str(Path(output_path).parent)

    command = [
        "ffmpeg",
        "-y",
        "-i",
        Path(input_path).name,
        "-vf",
        "scale=-2:480",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "23",
        "-c:a",
        "aac",
        "-b:a",
        "128k",
        Path(output_path).name,
    ]

    run_command(command, working_dir)


def run_extract_audio_ffmpeg(input_path: str, output_path: str):
    working_dir = str(Path(output_path).parent)

    command = [
        "ffmpeg",
        "-y",
        "-i",
        Path(input_path).name,
        "-vn",
        "-c:a",
        "libmp3lame",
        "-b:a",
        "192k",
        Path(output_path).name,
    ]

    run_command(command, working_dir)


def execute_overlay_job(
    input_bucket: str,
    input_object_key: str,
    subtitle_object_key: str,
    output_object_key: str,
    tmp_dir: str,
):
    input_suffix = Path(input_object_key).suffix or ".mp4"
    output_suffix = Path(output_object_key).suffix or ".mp4"

    input_path = os.path.join(tmp_dir, f"input{input_suffix}")
    subtitle_path = os.path.join(tmp_dir, "subtitle.srt")
    output_path = os.path.join(tmp_dir, f"output{output_suffix}")

    download_from_minio(input_bucket, input_object_key, input_path)
    download_from_minio(input_bucket, subtitle_object_key, subtitle_path)

    run_overlay_ffmpeg(input_path, subtitle_path, output_path)
    upload_to_minio(OUTPUT_BUCKET, output_object_key, output_path)


def execute_transcode_job(
    input_bucket: str,
    input_object_key: str,
    output_object_key: str,
    tmp_dir: str,
):
    input_suffix = Path(input_object_key).suffix or ".mp4"
    output_suffix = Path(output_object_key).suffix or ".mp4"

    input_path = os.path.join(tmp_dir, f"input{input_suffix}")
    output_path = os.path.join(tmp_dir, f"output{output_suffix}")

    download_from_minio(input_bucket, input_object_key, input_path)

    run_transcode_ffmpeg(input_path, output_path)
    upload_to_minio(OUTPUT_BUCKET, output_object_key, output_path)


def execute_extract_job(
    input_bucket: str,
    input_object_key: str,
    output_object_key: str,
    tmp_dir: str,
):
    input_suffix = Path(input_object_key).suffix or ".mp4"
    output_suffix = Path(output_object_key).suffix or ".mp3"

    input_path = os.path.join(tmp_dir, f"input{input_suffix}")
    output_path = os.path.join(tmp_dir, f"output{output_suffix}")

    download_from_minio(input_bucket, input_object_key, input_path)

    run_extract_audio_ffmpeg(input_path, output_path)
    upload_to_minio(OUTPUT_BUCKET, output_object_key, output_path)


def process_job(job_id: str):
    job = fetch_job_details(job_id)
    if not job:
        raise RuntimeError(f"Job not found in DB: {job_id}")

    parameters = job.get("parameters") or {}

    input_bucket = job["input_bucket"]
    input_object_key = job["input_object_key"]
    job_type = job["type"]

    output_object_key = build_output_object_key(job_type, input_object_key, job_id)

    print(f"[WORKER] Processing job {job_id} of type {job_type}")
    with tempfile.TemporaryDirectory(prefix=f"job-{job_id}-") as tmp_dir:
        if job_type == "OVERLAY":
            subtitle_object_key = parameters.get("subtitleObjectKey")
            if not subtitle_object_key:
                raise RuntimeError("Missing parameters.subtitleObjectKey")

            execute_overlay_job(
                input_bucket=input_bucket,
                input_object_key=input_object_key,
                subtitle_object_key=subtitle_object_key,
                output_object_key=output_object_key,
                tmp_dir=tmp_dir,
            )

        elif job_type == "TRANSCODE":
            execute_transcode_job(
                input_bucket=input_bucket,
                input_object_key=input_object_key,
                output_object_key=output_object_key,
                tmp_dir=tmp_dir,
            )

        elif job_type == "EXTRACT":
            execute_extract_job(
                input_bucket=input_bucket,
                input_object_key=input_object_key,
                output_object_key=output_object_key,
                tmp_dir=tmp_dir,
            )

        else:
            raise RuntimeError(f"Unsupported job type: {job_type}")

    mark_job_succeeded(job_id, OUTPUT_BUCKET, output_object_key)
    print(f"[WORKER] Job {job_id} SUCCEEDED with output {OUTPUT_BUCKET}/{output_object_key}")

def process_message(body: bytes):
    payload = json.loads(body.decode("utf-8"))
    job_id = payload["jobId"]

    print(f"[WORKER] Received jobId={job_id}")

    claimed = claim_job(job_id)
    if not claimed:
        print(f"[WORKER] Could not claim jobId={job_id}")
        return

    print(f"[WORKER] Claimed jobId={job_id} and marked RUNNING")

    try:
        process_job(job_id)
    except Exception as e:
        print(f"[WORKER] Job {job_id} FAILED: {e}")
        mark_job_failed(job_id, "JOB_EXECUTION_FAILED", str(e))
        raise


def callback(ch, method, properties, body):
    try:
        process_message(body)
        ch.basic_ack(delivery_tag=method.delivery_tag)
    except Exception as e:
        print(f"[ERROR] Failed to process message: {e}")
        ch.basic_ack(delivery_tag=method.delivery_tag)


def create_rabbitmq_channel():
    credentials = pika.PlainCredentials(RABBITMQ_USER, RABBITMQ_PASSWORD)
    connection = pika.BlockingConnection(
        pika.ConnectionParameters(
            host=RABBITMQ_HOST,
            port=RABBITMQ_PORT,
            credentials=credentials,
        )
    )
    channel = connection.channel()
    channel.queue_declare(queue=RABBITMQ_QUEUE, durable=True)
    channel.basic_qos(prefetch_count=1)
    return connection, channel


def main():
    print(f"[BOOT] Worker starting: {WORKER_ID}")
    print(f"[BOOT] RabbitMQ host: {RABBITMQ_HOST}")
    print(f"[BOOT] Postgres host: {POSTGRES_HOST}")
    print(f"[BOOT] MinIO endpoint: {MINIO_ENDPOINT}")

    while True:
        try:
            connection, channel = create_rabbitmq_channel()
            print(f"[BOOT] Connected to RabbitMQ, listening on {RABBITMQ_QUEUE}")

            channel.basic_consume(
                queue=RABBITMQ_QUEUE,
                on_message_callback=callback
            )
            channel.start_consuming()

        except Exception as e:
            print(f"[ERROR] Worker connection/process loop failed: {e}")
            print("[RETRY] Retrying in 5 seconds...")
            time.sleep(5)


if __name__ == "__main__":
    main()