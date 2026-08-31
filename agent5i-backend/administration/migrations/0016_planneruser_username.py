from django.db import migrations, models


def copy_email_to_username(apps, schema_editor):
    PlannerUser = apps.get_model("administration", "PlannerUser")
    for planner_user in PlannerUser.objects.all():
        planner_user.username = planner_user.email
        planner_user.save(update_fields=["username"])


class Migration(migrations.Migration):

    dependencies = [
        ("administration", "0015_planneruser"),
    ]

    operations = [
        migrations.AddField(
            model_name="planneruser",
            name="username",
            field=models.CharField(max_length=150, null=True),
        ),
        migrations.RunPython(copy_email_to_username, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="planneruser",
            name="username",
            field=models.CharField(max_length=150, unique=True),
        ),
    ]
