import json
import time

import pika

from .config import QUEUE_NAME, RABBITMQ_URL
from .database import connection
from .judge import run_cpp
from .pb import decode_task_info, encode_record_info


def process(record_id: int) -> None:
    db = connection()
    try:
        with db.cursor() as cursor:
            cursor.execute("UPDATE submissions SET status = 'JUDGING', started_at = NOW() WHERE record_id = %s AND status = 'QUEUED'", (record_id,))
            if cursor.rowcount == 0:
                db.rollback()
                return
            cursor.execute("SELECT source_code, task_id FROM submissions WHERE record_id = %s", (record_id,))
            submission = cursor.fetchone()
            cursor.execute("SELECT task_info FROM tasks WHERE task_id = %s", (submission["task_id"],))
            task = cursor.fetchone()
        db.commit()
        _, tests = decode_task_info(task["task_info"])
        result, test_results = run_cpp(submission["source_code"], tests)
        with db.cursor() as cursor:
            cursor.execute("UPDATE submissions SET status = 'SUCCESS', result = %s, record_info = %s, finished_at = NOW() WHERE record_id = %s AND status = 'JUDGING'", (result, encode_record_info(test_results), record_id))
        db.commit()
    except Exception:
        db.rollback()
        with db.cursor() as cursor:
            cursor.execute("UPDATE submissions SET status = 'ERROR', result = 'SYSTEM_ERROR', finished_at = NOW() WHERE record_id = %s AND status = 'JUDGING'", (record_id,))
        db.commit()
    finally:
        db.close()


def on_message(channel, method, properties, body):
    record_id = json.loads(body)["record_id"]
    process(record_id)
    channel.basic_ack(delivery_tag=method.delivery_tag)


def main():
    while True:
        try:
            connection_object = pika.BlockingConnection(pika.URLParameters(RABBITMQ_URL))
            break
        except pika.exceptions.AMQPConnectionError:
            time.sleep(3)
    channel = connection_object.channel()
    channel.queue_declare(queue=QUEUE_NAME, durable=True)
    channel.basic_qos(prefetch_count=1)
    channel.basic_consume(queue=QUEUE_NAME, on_message_callback=on_message, auto_ack=False)
    channel.start_consuming()


if __name__ == "__main__":
    main()
