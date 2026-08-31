from django.contrib.auth.models import Group, User
from django.db import models
from django.db.models.signals import post_delete
from django.dispatch import receiver


class KnowledgeBase(models.Model):
    owner = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="owned_knowledge_bases",
    )
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]


class KnowledgeBaseDocument(models.Model):
    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("indexed", "Indexed"),
        ("failed", "Failed"),
    ]

    knowledge_base = models.ForeignKey(
        KnowledgeBase,
        on_delete=models.CASCADE,
        related_name="documents",
    )
    uploaded_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        related_name="uploaded_kb_documents",
    )
    filename = models.CharField(max_length=500)
    blob_url = models.TextField(blank=True)
    chunk_count = models.IntegerField(default=0)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")
    indexed_at = models.DateTimeField(null=True, blank=True)
    error_message = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]


class KnowledgeBaseUserAccess(models.Model):
    ACCESS_CHOICES = [
        ("viewer", "Viewer"),
        ("editor", "Editor"),
        ("admin", "Admin"),
    ]

    knowledge_base = models.ForeignKey(
        KnowledgeBase,
        on_delete=models.CASCADE,
        related_name="user_access",
    )
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="kb_access")
    access_level = models.CharField(max_length=20, choices=ACCESS_CHOICES)
    granted_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        related_name="kb_grants",
    )
    granted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("knowledge_base", "user")


class KnowledgeBaseGroupAccess(models.Model):
    ACCESS_CHOICES = KnowledgeBaseUserAccess.ACCESS_CHOICES

    knowledge_base = models.ForeignKey(
        KnowledgeBase,
        on_delete=models.CASCADE,
        related_name="group_access",
    )
    group = models.ForeignKey(Group, on_delete=models.CASCADE, related_name="kb_access")
    access_level = models.CharField(max_length=20, choices=ACCESS_CHOICES)
    granted_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        related_name="kb_group_grants",
    )
    granted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("knowledge_base", "group")


@receiver(post_delete, sender=User)
def on_user_deleted(sender, instance, **kwargs):
    try:
        from knowledge_base.services import delete_user_chunks

        delete_user_chunks(instance.id)
    except Exception:
        # Keep user deletion resilient even if search cleanup fails.
        pass
