# Generated manually to make TokenUsage.agent nullable

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('administration', '0007_tokenusage_custom_agent_tokenusage_custom_supervisor'),
        ('agents', '0011_customsupervisoragent'),
    ]

    operations = [
        migrations.AlterField(
            model_name='tokenusage',
            name='agent',
            field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.CASCADE, to='agents.agent'),
        ),
    ]

