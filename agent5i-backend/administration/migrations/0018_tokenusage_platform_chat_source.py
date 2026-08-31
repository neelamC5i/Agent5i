# Generated manually for platform chat TokenUsage source

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('administration', '0017_alter_planneruser_email_non_unique'),
    ]

    operations = [
        migrations.AlterField(
            model_name='tokenusage',
            name='source',
            field=models.CharField(
                blank=True,
                choices=[
                    ('agent', 'Agent Execution'),
                    ('workflow', 'Workflow/Recipe Execution'),
                    ('workflow_chat', 'Workflow Chat'),
                    ('platform_chat', 'Platform Chat'),
                ],
                max_length=20,
                null=True,
            ),
        ),
    ]
