from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('recipes', '0002_recipe_is_solution'),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            database_operations=[
                migrations.RunSQL(
                    sql=(
                        'ALTER TABLE recipes_executionhistory '
                        'ADD COLUMN IF NOT EXISTS is_search_indexed boolean '
                        'NOT NULL DEFAULT false;'
                    ),
                    reverse_sql=(
                        'ALTER TABLE recipes_executionhistory '
                        'DROP COLUMN IF EXISTS is_search_indexed;'
                    ),
                ),
            ],
            state_operations=[
                migrations.AddField(
                    model_name='executionhistory',
                    name='is_search_indexed',
                    field=models.BooleanField(default=False),
                ),
            ],
        ),
    ]
