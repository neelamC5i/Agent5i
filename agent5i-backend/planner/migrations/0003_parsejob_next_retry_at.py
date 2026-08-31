"""
Add ParseJob.next_retry_at for transient-failure backoff.

Before this field, a transient parse failure (blob fetch, Azure VLM hiccup)
requeued the job as ``pending`` with no delay, so the drain loop re-claimed it
immediately and burned all ``max_attempts`` in milliseconds. ``next_retry_at``
gates re-claiming: ``_requeue_parse_job`` sets it to ``now + backoff(attempts)``
and ``claim_next_parse_job`` skips jobs whose retry time has not yet arrived.

Additive and non-breaking: the column is nullable, and NULL means "claimable
immediately" (the behaviour of every existing row and every first attempt).
"""

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("planner", "0002_backfill_blueprint_columns"),
    ]

    operations = [
        migrations.AddField(
            model_name="parsejob",
            name="next_retry_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
    ]
