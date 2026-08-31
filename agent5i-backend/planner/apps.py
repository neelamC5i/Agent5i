import logging
import os
import sys
import threading

from django.apps import AppConfig

logger = logging.getLogger(__name__)


class PlannerConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'planner'

    def ready(self):
        from planner.logging_config import configure_planner_logging

        configure_planner_logging()
        self._start_parse_sweep()

    def _start_parse_sweep(self):
        """Recover orphaned parse jobs left by a previous worker restart.

        Runs once per server process on a daemon thread so it never blocks app
        start. Skipped for management commands (migrate, shell, etc.) and, under
        the dev autoreloader, only runs in the reloaded child (RUN_MAIN=="true").
        """
        argv = sys.argv
        # Be conservative: only skip the obviously non-serving management commands.
        management_cmds = {"migrate", "makemigrations", "collectstatic", "shell",
                           "test", "createsuperuser", "check", "strip_drf_browsable_static"}
        if len(argv) > 1 and argv[1] in management_cmds:
            logger.debug("planner_parse_sweep_skipped reason=management_command command=%s", argv[1])
            return
        if "runserver" in argv and os.environ.get("RUN_MAIN") != "true":
            # Dev autoreloader: skip the watcher parent, run only in the child.
            logger.debug("planner_parse_sweep_skipped reason=autoreloader_parent")
            return

        def _runner():
            try:
                from django.db import connection

                from planner.services.parse_worker import sweep_stalled_and_pending
                logger.info("planner_parse_sweep_started")
                try:
                    sweep_stalled_and_pending()
                    logger.info("planner_parse_sweep_completed")
                finally:
                    connection.close()
            except Exception:
                logger.exception("planner startup parse sweep failed")

        threading.Thread(target=_runner, name="planner-parse-sweep", daemon=True).start()
        logger.debug("planner_parse_sweep_dispatched")
