from django.db import models
from django.contrib.auth.models import AbstractUser, BaseUserManager, User, Group
from recipes.models import Recipe, ExecutionHistory
from agents.models import Agent, CustomAgent, CustomSupervisorAgent, CustomSequentialAgent


class UserAccess(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    max_executions = models.IntegerField()
    max_tokens = models.IntegerField()
    executions_used = models.IntegerField()
    tokens_used = models.IntegerField()

    def __str__(self):
        return str(self.id)


class Notification(models.Model):
    receiver = models.ForeignKey(User, related_name='user_receiver', on_delete=models.CASCADE)
    sender = models.ForeignKey(User, related_name="user_sender", on_delete=models.CASCADE)
    is_opened = models.BooleanField(default=False)
    is_approved = models.BooleanField(default=False)
    request_time = models.DateTimeField(auto_now_add=True)
    recipe = models.ForeignKey(Recipe, on_delete=models.CASCADE, related_name="recipe_in_share")
    msg = models.TextField(blank=True)
    type = models.TextField(blank=True)

    def __str__(self):
        return str(self.id)


class TokenUsageHistory(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    tokens_used = models.IntegerField()
    reset_time = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"User: {self.user.username}, Tokens Used: {self.tokens_used}, Reset Time: {self.reset_time}"


class TokenUsage(models.Model):
    SOURCE_CHOICES = [
        ('agent', 'Agent Execution'),
        ('workflow', 'Workflow/Recipe Execution'),
        ('workflow_chat', 'Workflow Chat'),
        ('platform_chat', 'Platform Chat'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE)
    agent = models.ForeignKey(Agent, on_delete=models.CASCADE, null=True)
    custom_agent = models.ForeignKey(CustomAgent, on_delete=models.CASCADE, null=True)
    custom_supervisor = models.ForeignKey(CustomSupervisorAgent, on_delete=models.CASCADE, null=True)
    custom_sequential = models.ForeignKey(CustomSequentialAgent, on_delete=models.CASCADE, null=True)
    cost = models.DecimalField(max_digits=20, decimal_places=18, null=True)  # Adjusted for higher precision
    token_count = models.IntegerField(default=0, null=True)
    execution = models.ForeignKey(ExecutionHistory, on_delete=models.SET_NULL, null=True)
    timestamp = models.DateTimeField(auto_now_add=True)
    recipe = models.ForeignKey(Recipe, on_delete=models.CASCADE, related_name="token_usages", null=True)
    status = models.BooleanField(null=True)
    source = models.CharField(max_length=20, choices=SOURCE_CHOICES, null=True, blank=True)

    def __str__(self):
        try:
            username = self.user.username if self.user else "Unknown User"
            agent_name = self.agent.name if self.agent and hasattr(self.agent, 'name') else str(self.agent.id) if self.agent else "Unknown Agent"
            return f"TokenUsage - User: {username}, Agent: {agent_name}, Tokens: {self.token_count}, Cost: {self.cost}"
        except Exception as e:
            # Fallback to a safe representation if there are any issues
            return f"TokenUsage ID: {self.id}"


class Planner(models.Model):
    """Proxy model to hold UI-only module permissions for Planner."""

    class Meta:
        managed = False
        default_permissions = ()
        permissions = [
            ("view_planner", "Can view planner"),
        ]

    def __str__(self):
        return "Planner Permissions"


class Vault(models.Model):
    """Proxy model to hold UI-only module permissions for the Vault tab."""

    class Meta:
        managed = False
        default_permissions = ()
        permissions = [
            ("view_vault", "Can view vault"),
        ]

    def __str__(self):
        return "Vault permissions"


class PlannerUser(models.Model):
    username = models.CharField(max_length=150, unique=True)
    email = models.EmailField()
    password = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.username


class Credentials(models.Model):  # Credential Management System
    PROVIDER_CHOICES = [
        ('gemini', 'Gemini'),
        ('anthropic', 'Anthropic'),
        ('azure_openai', 'Azure OpenAI'),
        ('other', 'Other'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE)
    name = models.CharField(max_length=100, help_text="Friendly name for this credential")
    provider = models.CharField(max_length=50, choices=PROVIDER_CHOICES)
    api_key = models.CharField(max_length=255, blank=True, null=True, help_text="API Key for the provider")
    api_version = models.CharField(max_length=50, blank=True, null=True)
    base_url = models.URLField(max_length=255, blank=True, null=True, help_text="Custom endpoint URL if applicable")
    organization_id = models.CharField(max_length=100, blank=True, null=True)
    project_id = models.CharField(max_length=100, blank=True, null=True)
    region = models.CharField(max_length=50, blank=True, null=True)
    model_name = models.CharField(max_length=100, blank=True, null=True, help_text="Model name for the provider")

    # Configuration data that may vary by provider
    config_data = models.JSONField(blank=True, null=True, help_text="Additional configuration parameters")

    # Metadata
    is_active = models.BooleanField(default=True)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = "Credentials"
        unique_together = ['user', 'name']

    def __str__(self):
        return f"Credentials: {self.name} ({self.provider}) for {self.user.username}"


class ModelAccessRestriction(models.Model):
    """Restricts an LLM model to specific groups and/or users.
    If a record exists for a model_id, only the listed groups/users can use it.
    If no record exists, the model is available to everyone."""
    model_id = models.CharField(
        max_length=100, unique=True,
        help_text="Model key from config, e.g. gpt-4o, claude-sonnet-4.5"
    )
    allowed_groups = models.ManyToManyField(Group, blank=True, related_name="model_access_restrictions")
    allowed_users = models.ManyToManyField(User, blank=True, related_name="model_access_restrictions")

    class Meta:
        verbose_name = "Model Access Restriction"
        verbose_name_plural = "Model Access Restrictions"

    def __str__(self):
        return f"Restriction: {self.model_id}"


class ConcurrencyPermission(models.Model):
    """Users listed here are allowed to run workflow loop concurrency."""

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="concurrency_permission",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "concurrency_permission"
        verbose_name = "Concurrency Permission"
        verbose_name_plural = "Concurrency Permissions"

    def __str__(self):
        return f"Concurrency permission: {self.user.username}"
