from django.db import models
from django.contrib.auth.models import User


class Folder(models.Model):
    name = models.CharField(max_length=200, unique=True)
    description = models.TextField(blank=True)
    created_on = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey(User, on_delete=models.CASCADE)

    def __str__(self):
        return self.name

    class Meta:
        app_label = 'recipes'


class Recipe(models.Model):
    ENVIRONMENTS = [
        ('inactive', 'Inactive'),
        ('active', 'Active'),
    ]
    id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    author = models.ForeignKey(User, on_delete=models.CASCADE)
    workflow = models.JSONField(default=list)
    execution_method = models.TextField(default='manual')
    created_on = models.DateTimeField(auto_now_add=True)
    is_deleted = models.BooleanField(default=False)
    tokens_used = models.IntegerField(default=0)
    environment = models.CharField(
        max_length=20, choices=ENVIRONMENTS, default='inactive')
    folder = models.ForeignKey(
        Folder, on_delete=models.SET_NULL, null=True, blank=True)
    modified_on = models.DateTimeField(auto_now=True, null=True)
    is_solution = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['name', 'author'], name='unique_recipe_per_user')
        ]

    def __str__(self):
        return self.name


class ExecutionHistory(models.Model):
    id = models.AutoField(primary_key=True)
    recipe = models.ForeignKey(Recipe, on_delete=models.CASCADE)
    recipe_data = models.JSONField(default=list)
    status = models.CharField(max_length=100)
    stepwise_status = models.JSONField(default=list)
    stepwise_op = models.JSONField(default=list)
    error = models.TextField(blank=True)
    traceback = models.TextField(blank=True)
    executed_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True)
    tokens_used = models.IntegerField(default=0)
    is_search_indexed = models.BooleanField(default=False)

    def __str__(self):
        return str(self.id)

    def delete_old_entries(self, using=None):
        db = using or self._state.db or 'default'
        ids_to_clear = list(
            ExecutionHistory.objects.using(db)
            .filter(recipe_id=self.recipe_id)
            .order_by('-executed_at')
            .values_list('id', flat=True)[5:]
        )
        if ids_to_clear:
            ExecutionHistory.objects.using(db).filter(id__in=ids_to_clear).update(stepwise_op=[])

    def save(self, *args, **kwargs):
        is_new = self._state.adding
        using = kwargs.get('using')
        super().save(*args, **kwargs)
        if is_new:
            self.delete_old_entries(using=using)


class ExecutionInterrupt(models.Model):
    id = models.AutoField(primary_key=True)
    exec_history = models.OneToOneField(ExecutionHistory, on_delete=models.CASCADE)
    output = models.JSONField(default=dict)


class FlowRunRetrigger(models.Model):
    """Track retrigger attempts for crashed/zombie flow runs to prevent infinite loops."""
    id = models.AutoField(primary_key=True)
    flow_run_id = models.CharField(max_length=255, db_index=True, help_text="Prefect flow_run_id (UUID)")
    execution = models.ForeignKey(ExecutionHistory, on_delete=models.CASCADE, null=True, blank=True)
    recipe = models.ForeignKey(Recipe, on_delete=models.CASCADE, null=True, blank=True)
    original_state = models.CharField(max_length=50, help_text="State that triggered the retrigger (Crashed, Failed, etc.)")
    retrigger_count = models.IntegerField(default=0)
    max_retriggers = models.IntegerField(default=2)
    created_at = models.DateTimeField(auto_now_add=True)
    last_retriggered_at = models.DateTimeField(auto_now=True)
    new_flow_run_id = models.CharField(max_length=255, blank=True, null=True)

    class Meta:
        app_label = 'recipes'

    def __str__(self):
        return f"Retrigger {self.flow_run_id} (count={self.retrigger_count})"

    def can_retrigger(self):
        return self.retrigger_count < self.max_retriggers
