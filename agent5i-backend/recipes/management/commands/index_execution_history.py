from django.core.management.base import BaseCommand
from recipes.models import ExecutionHistory
from recipes.search_service import index_execution
from config.settings import CURRENT_DB


class Command(BaseCommand):
    help = "Index all unindexed ExecutionHistory records into per-user Azure AI Search indexes"

    def add_arguments(self, parser):
        parser.add_argument("--reindex-all", action="store_true",
                            help="Re-index even records already marked as indexed")
        parser.add_argument("--user-id", type=int, default=None,
                            help="Only index records for a specific user")
        parser.add_argument("--batch-size", type=int, default=50)

    def handle(self, *args, **options):
        qs = ExecutionHistory.objects.using(CURRENT_DB).filter(
            status__in=["Success", "Failed", "Completed"]
        ).select_related("recipe__author")

        if not options["reindex_all"]:
            qs = qs.filter(is_search_indexed=False)
        if options["user_id"]:
            qs = qs.filter(recipe__author_id=options["user_id"])

        total = qs.count()
        self.stdout.write(f"Indexing {total} execution history records...")

        batch_size = options["batch_size"]
        indexed, failed = 0, 0
        for execution in qs.iterator(chunk_size=batch_size):
            try:
                index_execution(execution.id, db_used=CURRENT_DB)
                indexed += 1
                if indexed % batch_size == 0:
                    self.stdout.write(f"  {indexed}/{total}")
            except Exception as e:
                self.stderr.write(f"  Failed execution {execution.id}: {e}")
                failed += 1

        self.stdout.write(self.style.SUCCESS(
            f"Done. Indexed {indexed}/{total} records. Failed: {failed}."
        ))