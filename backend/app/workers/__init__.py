"""Discovery worker package.

Provides a durable, PostgreSQL-coordinated background worker for executing
discovery jobs without Celery or any external queue.
"""

from app.workers.discovery_worker import DiscoveryWorker, main

__all__ = ["DiscoveryWorker", "main"]
