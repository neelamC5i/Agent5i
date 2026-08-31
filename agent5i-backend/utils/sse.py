import asyncio
import queue as _queue
import threading

from django.http import StreamingHttpResponse


def sync_from_async(async_gen):
    """Bridge an async generator to a sync generator for WSGI servers.

    ``manage.py runserver`` (wsgiref) cannot incrementally consume async
    iterators on StreamingHttpResponse — chunks are buffered until the stream
    ends. This runs the async generator on a daemon thread with its own event
    loop and forwards each item through a queue.
    """
    q = _queue.Queue()
    _DONE = object()

    async def _consume():
        try:
            async for item in async_gen:
                q.put(item)
        except Exception as exc:
            q.put(exc)
        finally:
            q.put(_DONE)

    def _run():
        asyncio.run(_consume())

    threading.Thread(target=_run, daemon=True, name="sse-async-bridge").start()

    while True:
        item = q.get()
        if item is _DONE:
            return
        if isinstance(item, Exception):
            raise item
        yield item


def is_asgi_request(request) -> bool:
    """True when the request is served by an ASGI stack (uvicorn/daphne)."""
    return request is not None and "wsgi.version" not in request.META


def sse_streaming_response(event_stream, *, request=None):
    """Build an SSE response tuned for nginx/ASGI (no proxy buffering).

    When ``request`` is a WSGI request (e.g. ``runserver``), async event streams
    are bridged to a sync generator so chunks flush as they are produced.
    """
    if request is not None and not is_asgi_request(request):
        if hasattr(event_stream, "__aiter__"):
            event_stream = sync_from_async(event_stream)

    response = StreamingHttpResponse(
        event_stream,
        content_type="text/event-stream; charset=utf-8",
    )
    response["Cache-Control"] = "no-cache, no-transform"
    response["X-Accel-Buffering"] = "no"
    return response
