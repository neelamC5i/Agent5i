from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('administration', '0010_add_source_to_tokenusage'),
    ]

    operations = [
        migrations.CreateModel(
            name='Planner',
            fields=[],
            options={
                'managed': False,
                'default_permissions': (),
                'permissions': [
                    ('view_planner', 'Can view planner'),
                ],
            },
        ),
    ]
