from django.db import migrations

MODEL_COSTS = [
    ("gpt-5.3-chat",  0.002000,  0.016000),
    ("gpt-5.4-nano",  0.000075,  0.000600),
    ("gpt-5.4",       0.003000,  0.020000),
    ("gpt-5.4-mini",  0.000250,  0.001500),
]

def populate_model_costs(apps, schema_editor):
    ModelCost = apps.get_model("agents", "ModelCost")
    ModelCost.objects.bulk_create([
        ModelCost(
            model_name=name,
            input_cost_per_1k=input_cost,
            output_cost_per_1k=output_cost,
        )
        for name, input_cost, output_cost in MODEL_COSTS
    ])


def depopulate_model_costs(apps, schema_editor):
    ModelCost = apps.get_model("agents", "ModelCost")
    ModelCost.objects.filter(
        model_name__in=[row[0] for row in MODEL_COSTS]
    ).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('agents', '0023_auto_20260401_1253'),
    ]

    operations = [
        migrations.RunPython(populate_model_costs, depopulate_model_costs)
    ]