from django.db import models
from django.contrib.auth.models import User, Group
from tools.models import Tool
import uuid


class Category(models.Model):
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)

    def __str__(self):
        return self.name


class Agent(models.Model):
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    category = models.ForeignKey(Category, on_delete=models.CASCADE)
    input_params = models.JSONField(blank=True, default=list)
    output_params = models.JSONField(default=list)

    def __str__(self):
        return self.name


class CustomAgent(models.Model):
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    system_prompt = models.TextField(blank=True)
    input_params = models.JSONField(blank=True, default=list)
    guardrails = models.JSONField(blank=True, default=dict)
    output_params = models.JSONField(default=list)
    rules = models.JSONField(default=list)
    tools = models.JSONField(default=list)
    use_mcp_tools = models.BooleanField(default=False)
    mcp_tools = models.JSONField(blank=True, default=list)
    skills = models.JSONField(blank=True, default=list)
    created_by = models.ForeignKey(User, on_delete=models.CASCADE)
    created_on = models.DateTimeField(auto_now_add=True)
    is_deleted = models.BooleanField(default=False)
    status = models.CharField(max_length=20, choices=[
        ('inactive', 'Inactive'),
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
        ('archived', 'Archived'),
    ], default='inactive')
    category = models.CharField(max_length=100, blank=True, default='')
    guardrails = models.JSONField(blank=True, null=True, default=None)
    blob_name = models.CharField(max_length=500, blank=True, null=True, default=None)

    def __str__(self):
        return self.name


class CustomSupervisorAgent(models.Model):
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    supervisor_config = models.JSONField(default=dict)  # Supervisor configuration (system_prompt, rules, model, temperature, tokens, tools, outputType, input_variables)
    workers_config = models.JSONField(default=list)  # List of worker agent configurations
    max_iterations = models.IntegerField(default=10)
    logging_config = models.JSONField(default=dict, blank=True)  # Logging configuration
    created_by = models.ForeignKey(User, on_delete=models.CASCADE)
    created_on = models.DateTimeField(auto_now_add=True)
    is_deleted = models.BooleanField(default=False)
    status = models.CharField(max_length=20, choices=[
        ('inactive', 'Inactive'),
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
        ('archived', 'Archived'),
    ], default='inactive')

    def __str__(self):
        return self.name


class CustomSequentialAgent(models.Model):
    """
    Model for storing custom sequential multi-agent configurations.
    
    Sequential agents connect nodes in sequence: Node1 -> Node2 -> Node3 -> ... -> NodeN
    Each node can be configured independently with system prompts, rules, tools, etc.
    """
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    nodes_config = models.JSONField(default=list)  # List of node agent configurations (each node has: name, system_prompt, rules, model, temperature, tokens, tools, outputType, input_variables)
    logging_config = models.JSONField(default=dict, blank=True)  # Logging configuration
    created_by = models.ForeignKey(User, on_delete=models.CASCADE)
    created_on = models.DateTimeField(auto_now_add=True)
    is_deleted = models.BooleanField(default=False)
    status = models.CharField(max_length=20, choices=[
        ('inactive', 'Inactive'),
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
        ('archived', 'Archived'),
    ], default='inactive')

    def __str__(self):
        return self.name


# TODO: should be moved to a sperate 'core' app
class StatusManagement(models.Model):
    id = models.AutoField(primary_key=True)
    agent = models.ForeignKey(CustomAgent, on_delete=models.CASCADE, null=True, blank=True)
    tool = models.ForeignKey(Tool, on_delete=models.CASCADE, null=True, blank=True)
    status_from = models.CharField(max_length=20, choices=[
        ('inactive', 'Inactive'),
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
        ('archived', 'Archived'),
    ], default='inactive')
    status_to = models.CharField(max_length=20, choices=[
        ('inactive', 'Inactive'),
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
        ('archived', 'Archived'),
    ], default='inactive')
    status_changed_by = models.ForeignKey(User, on_delete=models.CASCADE)
    status_changed_on = models.DateTimeField(auto_now_add=True)
    comments = models.TextField(blank=True)
    status_type = models.CharField(max_length=20, choices=[
        ('agent', 'Agent'),
        ('tool', 'Tool'),
    ], default='agent')

    def __str__(self):
        if self.agent:
            return f"Comment {self.id} for agent {self.agent.name}"
        elif self.tool:
            return f"Comment {self.id} for tool {self.tool.name}"
        return f"Comment {self.id}"
    
    
class AllowedAgents(models.Model):
    selfid = models.AutoField(primary_key=True)
    category = models.ForeignKey(Category, on_delete=models.CASCADE)
    group = models.ForeignKey(Group, on_delete=models.CASCADE)

    def __str__(self):
        return f"AllowedAgent {self.selfid} - {self.category.name} for {self.group.name}"
    
    
class ChatHistory(models.Model):

    user = models.ForeignKey(User, on_delete=models.CASCADE)
    agent_name = models.CharField(max_length=90)
    tab_name = models.CharField(max_length=255, default="", blank=True)
    tab_id = models.UUIDField(default=uuid.uuid4, editable=False)
    chat_history = models.JSONField(default=list, blank=True)
    current_chat_history = models.JSONField(default=list, blank=True)
    chat_len = models.IntegerField(default=0)
    chat_summary = models.TextField(null=True, blank=True)
    file_path = models.CharField(max_length=500, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    is_deleted = models.BooleanField(default=False)

    def __str__(self):
        return f"user={self.user_id}, tab={self.tab_id}"
    

class UserMemory(models.Model):
    id = models.AutoField(primary_key=True)
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    memories = models.TextField(null=True, blank=True)  
    agent_name = models.CharField(max_length=90, null=True, blank=True)
    created_on = models.DateTimeField(auto_now_add=True)
    updated_on = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Memory for {self.user.username} at {self.created_on}"


class ModelCost(models.Model):
    model_name = models.CharField(max_length=100, unique=True)
    input_cost_per_1k = models.DecimalField(max_digits=12, decimal_places=6)
    output_cost_per_1k = models.DecimalField(max_digits=12, decimal_places=6)
    created_on = models.DateTimeField(auto_now_add=True)
    updated_on = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.model_name
