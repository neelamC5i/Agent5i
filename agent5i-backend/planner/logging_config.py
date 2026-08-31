"""Terminal logging configuration for the planner application.

The project root logger is configured by several legacy modules at import time.
Some of those modules set it to DEBUG and attach message-only handlers, which
causes planner records to lose operational context and enables verbose OpenAI
SDK logs that may contain complete prompts.  Planner therefore owns a dedicated
handler and does not propagate records to the root logger.
"""

from __future__ import annotations

import logging
import os

_HANDLER_MARKER = "_planner_console_handler"
_DEFAULT_LEVEL = "INFO"
_DEPENDENCY_LOGGERS = (
    "azure",
    "httpcore",
    "httpx",
    "langchain",
    "langchain_core",
    "langchain_openai",
    "openai",
    "requests",
    "urllib3",
)


def _configured_level() -> int:
    """Resolve PLANNER_LOG_LEVEL, falling back safely to INFO."""
    configured = os.getenv("PLANNER_LOG_LEVEL", _DEFAULT_LEVEL).upper()
    level = logging.getLevelName(configured)
    return level if isinstance(level, int) else logging.INFO


def configure_planner_logging() -> None:
    """Install the planner's idempotent production console configuration."""
    level = _configured_level()
    planner_logger = logging.getLogger("planner")

    handler = next(
        (
            existing
            for existing in planner_logger.handlers
            if getattr(existing, _HANDLER_MARKER, False)
        ),
        None,
    )
    if handler is None:
        handler = logging.StreamHandler()
        setattr(handler, _HANDLER_MARKER, True)
        handler.setFormatter(
            logging.Formatter(
                fmt=(
                    "%(asctime)s %(levelname)s %(name)s "
                    "process=%(process)d thread=%(threadName)s %(message)s"
                ),
                datefmt="%Y-%m-%dT%H:%M:%S%z",
            )
        )
        planner_logger.addHandler(handler)

    handler.setLevel(level)
    planner_logger.setLevel(level)
    planner_logger.disabled = False
    planner_logger.propagate = False

    # The OpenAI SDK logs full request options at DEBUG, including prompts.
    # Keep all transport/LLM dependency diagnostics at warning or above even
    # when a legacy module later lowers the root logger's threshold.
    for logger_name in _DEPENDENCY_LOGGERS:
        logging.getLogger(logger_name).setLevel(logging.WARNING)

    planner_logger.info(
        "planner_logging_configured level=%s handler=console propagate=false",
        logging.getLevelName(level),
    )
