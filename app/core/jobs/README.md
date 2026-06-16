# Enterprise Celery Jobs Module

This module provides the configuration and core setup for background task processing using **Celery** with **Valkey** (Redis alternative) as the high-performance broker and result backend. 

It is designed for high reliability, fairness, and crash-resiliency in a distributed production environment.

## Key Features & Enterprise Configuration

We have enabled advanced Celery features by default to ensure production-grade stability:

1. **Late Acknowledgments (`task_acks_late = True`)**
   - By default, Celery acknowledges a task the moment it is received by the worker. If the worker crashes mid-execution, the task is lost. 
   - With Late ACKs, the task is only acknowledged *after* it successfully returns. If the worker dies unexpectedly, the broker automatically requeues the task to another worker.

2. **Crash Requeueing (`task_reject_on_worker_lost = True`)**
   - Works in tandem with Late ACKs to immediately reject and requeue tasks if the child process executing them is killed (e.g., OOM killer, system crash).

3. **Fair Dispatching (`worker_prefetch_multiplier = 1`)**
   - Prevents a single worker from hoarding tasks. This is critical if some tasks take longer than others, ensuring idle workers immediately pick up available work rather than waiting behind a busy worker's queue.

4. **Resource Timeouts (`task_time_limit` & `task_soft_time_limit`)**
   - **Soft Limit (25 mins):** Raises a `SoftTimeLimitExceeded` exception, giving the task a chance to catch the exception and clean up resources gracefully.
   - **Hard Limit (30 mins):** The OS aggressively kills the worker process, preventing infinite hangs or memory leaks from paralyzing the queue.

5. **Connection Pooling (`broker_pool_limit = 10`)**
   - Limits the maximum number of connections to Valkey, preventing connection exhaustion under extreme load.

## Defining and Registering Tasks

Jobs should be defined within their respective domain/feature modules (e.g., `app/features/notifications/jobs.py`) and auto-discovered.

### Example Task:
```python
from app.core.jobs.celery_app import celery_app
from celery.exceptions import SoftTimeLimitExceeded

@celery_app.task(bind=True, max_retries=3)
def send_email_task(self, email: str, content: str):
    try:
        # Implementation...
        pass
    except SoftTimeLimitExceeded:
        # Graceful cleanup
        return "Task timed out cleanly"
    except Exception as exc:
        # Exponential backoff retry
        raise self.retry(exc=exc, countdown=2 ** self.request.retries)
```

### Auto-Discovery:
Ensure that your new feature module is added to the `autodiscover_tasks` list inside `app/core/jobs/celery_app.py`.

## Running the Workers

### Start a Celery Worker
```bash
celery -A app.core.jobs.celery_app worker --loglevel=info -c 4
```
*(Where `-c 4` specifies 4 concurrent worker processes).*

### Start Celery Beat (For Cron/Periodic Tasks)
Celery Beat handles scheduled tasks (e.g., daily cleanups). It runs as a separate process:
```bash
celery -A app.core.jobs.celery_app beat --loglevel=info
```
