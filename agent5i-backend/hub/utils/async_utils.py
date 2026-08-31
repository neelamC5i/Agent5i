import asyncio
import threading
from contextlib import nullcontext


def run_async_in_new_thread(coro_factory, prefect_context=None):
    """
    Run an async coroutine in a brand-new thread with its own event loop.

    Under Gunicorn + UvicornWorker (ASGI), Django dispatches sync views via
    asgiref.sync_to_async(thread_sensitive=True), pinning them to a single
    "main" thread. If that view calls asyncio.run() and the coroutine then
    awaits a sync_to_async-wrapped function (Django ORM, etc.), asgiref tries
    to dispatch the inner sync work back to the same blocked thread → deadlock.

    A fresh thread has no asgiref thread-sensitive owner, so nested
    sync_to_async calls use a normal executor instead of deadlocking.
    Under WSGI (runserver) this is equally safe.

    IMPORTANT: Do NOT copy the outer context (via contextvars.copy_context)
    into this thread.  Doing so propagates asgiref's internal ContextVars
    (e.g. _current_thread_executor) which causes sync_to_async(thread_sensitive=True)
    to try dispatching back to the outer Django event loop, producing a deadlock
    because the result future lives on the NEW event loop, not the outer one.

    If a caller needs specific ContextVar values inside the coroutine they should
    set them explicitly at the top of coro_factory() before any awaits.

    ``prefect_context`` is an explicitly serialized Prefect run context. Unlike
    copying every ContextVar, hydrating only this context is safe and lets logs
    emitted in the runner thread remain associated with the parent task run.

    coro_factory is a zero-arg callable that creates the coroutine, ensuring
    it is constructed inside the new thread's event loop.
    """
    box = {}

    def runner():
        try:
            context = nullcontext()
            if prefect_context is not None:
                from prefect.context import hydrated_context

                context = hydrated_context(prefect_context)

            with context:
                box["result"] = asyncio.run(coro_factory())
        except BaseException as e:  # noqa: BLE001
            box["exc"] = e

    t = threading.Thread(target=runner, name="agent-asyncio-runner", daemon=True)
    t.start()
    t.join()

    if "exc" in box:
        raise box["exc"]
    return box["result"]
