from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('administration', '0011_add_planner_permissions'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ('auth', '0012_alter_user_first_name_max_length'),
    ]

    operations = [
        migrations.CreateModel(
            name='ModelAccessRestriction',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('model_id', models.CharField(help_text='Model key from config, e.g. gpt-4o, claude-sonnet-4.5', max_length=100, unique=True)),
                ('allowed_groups', models.ManyToManyField(blank=True, related_name='model_access_restrictions', to='auth.group')),
                ('allowed_users', models.ManyToManyField(blank=True, related_name='model_access_restrictions', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'verbose_name': 'Model Access Restriction',
                'verbose_name_plural': 'Model Access Restrictions',
            },
        ),
    ]

