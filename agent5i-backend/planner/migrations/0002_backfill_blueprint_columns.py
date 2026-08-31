"""
Backfill the current_blueprint / reimagined_blueprint columns from the
conversation_state JSON blob.

Conversations created after the FastAPI -> Django migration had their generated
As-Is map written only into conversation_state["current_blueprint"] because the
chat endpoint never called update_blueprint(). Project Logs reads the dedicated
columns (has_blueprint / ConversationDetailSerializer.current_blueprint), so those
maps were invisible on reload. This migration recovers them by copying the map
out of the state blob into the canonical columns wherever the column is still
NULL but the blob holds a usable map.

Forward-only: it only fills NULL columns and never overwrites existing data, so
re-running is a no-op. The reverse is intentionally a no-op (we do not null out
recovered data).
"""

from django.db import migrations


def _usable_map(value):
    """A map is usable if it is a dict carrying a non-empty ``nodes`` list."""
    return (
        isinstance(value, dict)
        and isinstance(value.get("nodes"), list)
        and len(value["nodes"]) > 0
    )


def backfill_blueprint_columns(apps, schema_editor):
    Conversation = apps.get_model("planner", "Conversation")

    # Only inspect rows where at least one column is still NULL; the state blob
    # is the only place the lost maps could live.
    candidates = Conversation.objects.filter(
        current_blueprint__isnull=True
    ) | Conversation.objects.filter(reimagined_blueprint__isnull=True)

    for conv in candidates.iterator():
        cs = conv.conversation_state or {}
        update_fields = []

        if conv.current_blueprint is None:
            bp = cs.get("current_blueprint")
            if _usable_map(bp):
                conv.current_blueprint = bp
                update_fields.append("current_blueprint")
                if conv.last_edited_at is None:
                    conv.last_edited_at = conv.updated_at
                    update_fields.append("last_edited_at")

        if conv.reimagined_blueprint is None:
            rb = cs.get("reimagined_blueprint")
            if _usable_map(rb):
                conv.reimagined_blueprint = rb
                update_fields.append("reimagined_blueprint")
                if conv.last_reimagined_at is None:
                    conv.last_reimagined_at = conv.updated_at
                    update_fields.append("last_reimagined_at")

        if update_fields:
            conv.save(update_fields=update_fields)


def noop_reverse(apps, schema_editor):
    """Intentionally irreversible: do not null out recovered map data."""
    pass


class Migration(migrations.Migration):

    dependencies = [
        ("planner", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(backfill_blueprint_columns, noop_reverse),
    ]
