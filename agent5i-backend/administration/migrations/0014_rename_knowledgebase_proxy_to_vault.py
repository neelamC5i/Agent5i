from django.db import migrations


def forwards(apps, schema_editor):
    ContentType = apps.get_model("contenttypes", "ContentType")
    Permission = apps.get_model("auth", "Permission")

    ct = ContentType.objects.filter(app_label="administration", model="knowledgebase").first()
    if not ct:
        return
    Permission.objects.filter(content_type=ct, codename="view_knowledge_base").update(
        codename="view_vault",
        name="Can view vault",
    )
    ct.model = "vault"
    ct.save(update_fields=["model"])


def backwards(apps, schema_editor):
    ContentType = apps.get_model("contenttypes", "ContentType")
    Permission = apps.get_model("auth", "Permission")

    ct = ContentType.objects.filter(app_label="administration", model="vault").first()
    if not ct:
        return
    Permission.objects.filter(content_type=ct, codename="view_vault").update(
        codename="view_knowledge_base",
        name="Can view knowledge base",
    )
    ct.model = "knowledgebase"
    ct.save(update_fields=["model"])


class Migration(migrations.Migration):

    dependencies = [
        ("administration", "0013_add_knowledge_base_permissions"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            database_operations=[
                migrations.RunPython(forwards, backwards),
            ],
            state_operations=[
                migrations.RenameModel(
                    old_name="KnowledgeBase",
                    new_name="Vault",
                ),
                migrations.AlterModelOptions(
                    name="Vault",
                    options={
                        "managed": False,
                        "default_permissions": (),
                        "permissions": [("view_vault", "Can view vault")],
                    },
                ),
            ],
        ),
    ]
