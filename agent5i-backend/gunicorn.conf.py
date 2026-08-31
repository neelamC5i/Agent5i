import threading

workers = 3
worker_class = "uvicorn.workers.UvicornWorker"
bind = "0.0.0.0:8000"
timeout = 300


def post_fork(server, worker):
    """Reinitialize the Langfuse client in each worker after fork.

    The module-level client is created in the master process; forked workers
    inherit its internal HTTP connections which are not safe to share.
    """
    import langfuse_client
    from langfuse import Langfuse  # noqa: PLC0415

    langfuse_client.langfuse = Langfuse()
    threading.Thread(target=langfuse_client.auth_check_with_retry, daemon=True).start()
