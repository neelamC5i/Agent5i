from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('administration', '0012_modelaccessrestriction'),
    ]

    operations = [
        migrations.CreateModel(
            name='KnowledgeBase',
            fields=[],
            options={
                'managed': False,
                'default_permissions': (),
                'permissions': [
                    ('view_knowledge_base', 'Can view knowledge base'),
                ],
            },
        ),
    ]
