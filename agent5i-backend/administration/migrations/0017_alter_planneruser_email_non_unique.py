from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("administration", "0016_planneruser_username"),
    ]

    operations = [
        migrations.AlterField(
            model_name="planneruser",
            name="email",
            field=models.EmailField(max_length=254),
        ),
    ]
