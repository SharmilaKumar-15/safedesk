"""RabbitMQ. Each message holds only a run id. The real state stays in PostgreSQL."""

import logging
import uuid
from collections.abc import Callable

import pika

from app.config import settings

log = logging.getLogger("safedesk.queue")
QUEUE = "safedesk.runs"


def _connect() -> pika.BlockingConnection:
    parameters = pika.URLParameters(settings.rabbitmq_url)
    parameters.heartbeat = 600  # longer than one run needs, so RabbitMQ does not drop a busy worker
    parameters.socket_timeout = 5
    return pika.BlockingConnection(parameters)


def publish_run(run_id: uuid.UUID) -> None:
    """Tell the workers that a run is ready.

    If RabbitMQ is down the run is not lost: it stays "queued" in the database
    and the worker's sweeper sends it again later.
    """
    try:
        connection = _connect()
        try:
            channel = connection.channel()
            channel.queue_declare(QUEUE, durable=True)
            channel.basic_publish(
                "", QUEUE, str(run_id).encode(), pika.BasicProperties(delivery_mode=pika.DeliveryMode.Persistent)
            )
        finally:
            connection.close()
    except (pika.exceptions.AMQPError, OSError) as error:
        log.warning("Could not publish run %s, the sweeper will retry: %r", run_id, error)


def consume_runs(handle: Callable[[uuid.UUID], None]) -> None:
    """Wait for runs and handle them one at a time. Start more workers to handle more at once."""
    channel = _connect().channel()
    channel.queue_declare(QUEUE, durable=True)
    channel.basic_qos(prefetch_count=1)

    def on_message(channel, method, _properties, body: bytes) -> None:
        try:
            run_id = uuid.UUID(body.decode())
        except ValueError:
            log.error("Dropped a message that is not a run id")
        else:
            handle(run_id)
        channel.basic_ack(method.delivery_tag)

    channel.basic_consume(QUEUE, on_message)
    log.info("Waiting for runs")
    channel.start_consuming()
