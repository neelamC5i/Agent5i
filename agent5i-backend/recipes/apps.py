import logging

from django.apps import AppConfig, apps


logger = logging.getLogger(__name__)

class RecipesConfig(AppConfig):
    name = "recipes"

    def ready(self):
        from django.db.models.signals import post_save
        from django.dispatch import receiver

        ExecutionHistory = apps.get_model("recipes", "ExecutionHistory")

        @receiver(
            post_save,
            sender=ExecutionHistory,
            dispatch_uid="recipes.executionhistory.post_save.index",
            weak=False,
        )
        def on_execution_saved(sender, instance, **kwargs):
            logger.info("Signal fired.")
            # Only index terminal states; skip intermediate saves
            status = (instance.status or "").strip().lower()
            if status not in ("success", "failed", "completed"):
                return
            if instance.is_search_indexed:
                return

            import threading
            from recipes.search_service import index_execution

            db_used = instance._state.db or "default"

            def run_indexing():
                try:
                    index_execution(instance.id, db_used=db_used)
                except Exception:
                    logger.exception(
                        "ExecutionHistory indexing failed for id=%s db=%s",
                        instance.id,
                        db_used,
                    )

            threading.Thread(
                target=run_indexing,
                daemon=True,
            ).start()