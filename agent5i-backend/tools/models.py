from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone

def default_created_by():
    return [0]

class Tool(models.Model):
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    input_params = models.JSONField(blank=True, default=list)
    output_params = models.JSONField(blank=True, default=list)
    custom_built = models.BooleanField(default=False)
    created_by = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True)
    created_on = models.DateTimeField(auto_now_add=True, null=True, blank=True)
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


class AgentTool(models.Model):
    name = models.CharField(max_length=100)
    created_by = models.JSONField(blank=True, default=default_created_by)  
    is_deleted = models.BooleanField(default=False)  
    
    def __str__(self):
        return self.name


class MCPTool(models.Model):
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    input_params = models.JSONField(blank=True, default=list)
    output_params = models.JSONField(blank=True, default=list)
    created_on = models.DateTimeField(auto_now_add=True, null=True, blank=True)
    is_deleted = models.BooleanField(default=False)
    created_by = models.JSONField(blank=True, default=default_created_by)

    def __str__(self):
        return self.name

class OutlookCredential(models.Model):
    user = models.ForeignKey( User, on_delete=models.CASCADE, related_name='outlook_credentials')
    account_email = models.EmailField(help_text="The email address of the connected Outlook account", blank=True, null=True)
    access_token = models.TextField()
    refresh_token = models.TextField()
    expires_at = models.DateTimeField(help_text="The exact time the access_token expires")

    scopes = models.TextField(help_text="Space-separated list of granted scopes", blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('user', 'account_email')

    def is_token_valid(self):
        if not self.expires_at:
            return False
        return timezone.now() < (self.expires_at - timezone.timedelta(minutes=1))

    def __str__(self):
        return f"Outlook Creds for {self.user} ({self.account_email})"