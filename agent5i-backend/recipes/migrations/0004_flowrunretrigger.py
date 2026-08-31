from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('recipes', '0003_executionhistory_is_search_indexed'),
    ]

    operations = [
        migrations.CreateModel(
            name='FlowRunRetrigger',
            fields=[
                ('id', models.AutoField(primary_key=True, serialize=False)),
                ('flow_run_id', models.CharField(db_index=True, help_text='Prefect flow_run_id (UUID)', max_length=255)),
                ('original_state', models.CharField(help_text='State that triggered the retrigger (Crashed, Failed, etc.)', max_length=50)),
                ('retrigger_count', models.IntegerField(default=0)),
                ('max_retriggers', models.IntegerField(default=2)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('last_retriggered_at', models.DateTimeField(auto_now=True)),
                ('new_flow_run_id', models.CharField(blank=True, max_length=255, null=True)),
                ('execution', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, to='recipes.executionhistory')),
                ('recipe', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, to='recipes.recipe')),
            ],
            options={
                'app_label': 'recipes',
            },
        ),
    ]
