"""
Planner models.

Migrated from the standalone Planner backend (FastAPI/SQLAlchemy) into Django ORM.
Tenant isolation is replaced by user/group-based ownership. The Django auth User
model is used directly via ForeignKey.
"""

import uuid

from django.conf import settings
from django.db import models


# ---------------------------------------------------------------------------
# Conversation — chat session with messages, blueprint state
# ---------------------------------------------------------------------------


class Conversation(models.Model):
    """
    Persists chat sessions including message history, current blueprint,
    reimagined blueprint, and conversation state machine data.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="planner_conversations",
    )
    domain = models.CharField(max_length=100, blank=True, default="")

    # Conversation data (stored as JSON)
    messages = models.JSONField(default=list, blank=True)
    current_blueprint = models.JSONField(null=True, blank=True)
    reimagined_blueprint = models.JSONField(null=True, blank=True)
    conversation_state = models.JSONField(default=dict, blank=True)

    # Metadata
    title = models.CharField(max_length=255, blank=True, default="")
    is_active = models.BooleanField(default=True)

    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    last_message_at = models.DateTimeField(auto_now_add=True)
    last_edited_at = models.DateTimeField(null=True, blank=True)
    last_reimagined_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-updated_at"]
        indexes = [
            models.Index(fields=["user", "is_active"], name="idx_planner_conv_user_active"),
            models.Index(fields=["user", "updated_at"], name="idx_planner_conv_user_updated"),
        ]

    def __str__(self):
        return f"{self.title or 'Untitled'} ({self.id})"


# ---------------------------------------------------------------------------
# ManualProcessVersion — versioned process maps (DEFAULT / WORKING)
# ---------------------------------------------------------------------------


class ManualProcessVersion(models.Model):
    """
    Versioned manual-editor process storage.

    - DEFAULT processes are immutable (AI-generated baseline).
    - WORKING processes are user-editable versions derived from a DEFAULT.
    - chart_id groups all versions of one logical process map.
    """

    PROCESS_TYPE_CHOICES = [
        ("DEFAULT", "Default"),
        ("WORKING", "Working"),
    ]

    id = models.CharField(max_length=64, primary_key=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="planner_processes_created",
    )
    chart_id = models.CharField(max_length=64, db_index=True)
    process_type = models.CharField(max_length=10, choices=PROCESS_TYPE_CHOICES)

    name = models.CharField(max_length=255)
    description = models.TextField(blank=True, default="")
    domain = models.CharField(max_length=100, db_index=True)

    nodes = models.JSONField(default=list)
    edges = models.JSONField(default=list)

    # Authorship
    created_by_name = models.CharField(max_length=255, blank=True, default="")
    edited_by_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="planner_processes_edited",
    )
    edited_by_name = models.CharField(max_length=255, blank=True, default="")

    # Lineage
    derived_from = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="derivatives",
    )
    previous_version = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="next_versions",
    )

    immutable = models.BooleanField(default=False)
    generated_by = models.CharField(max_length=50, blank=True, null=True)
    edit_metadata = models.JSONField(null=True, blank=True)
    conversation = models.ForeignKey(
        Conversation,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="process_versions",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    row_version = models.IntegerField(default=1)

    class Meta:
        indexes = [
            models.Index(
                fields=["chart_id", "process_type"],
                name="idx_planner_mpv_chart_type",
            ),
            models.Index(fields=["user", "created_at"], name="idx_planner_mpv_user_created"),
        ]
        constraints = [
            models.CheckConstraint(
                check=models.Q(process_type__in=["DEFAULT", "WORKING"]),
                name="ck_planner_mpv_process_type",
            ),
        ]

    def __str__(self):
        return f"{self.name} ({self.process_type}) [{self.chart_id}]"


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------


class Dashboard(models.Model):
    """Planner dashboards with optional brand/country/department filtering."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="planner_dashboards",
    )
    name = models.CharField(max_length=255)
    brand = models.CharField(max_length=100, blank=True, default="")
    country = models.CharField(max_length=100, blank=True, default="")
    department = models.CharField(max_length=100, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


# ---------------------------------------------------------------------------
# PromptSuggestion
# ---------------------------------------------------------------------------


class PromptSuggestion(models.Model):
    """AI-generated prompt suggestions per user per domain."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="planner_suggestions",
    )
    domain = models.CharField(max_length=100, blank=True, default="")
    title = models.CharField(max_length=255)
    description = models.TextField()
    prompt_text = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["user", "domain", "is_active"],
                name="idx_plnr_suggest_usr_domain",
            ),
            models.Index(fields=["user", "created_at"], name="idx_plnr_suggest_usr_ts"),
        ]

    def __str__(self):
        return self.title


# ---------------------------------------------------------------------------
# Upload pipeline models
# ---------------------------------------------------------------------------


class UploadSession(models.Model):
    """
    Groups artifacts uploaded together.

    Lifecycle: pending → parsing → ready_to_synthesize → synthesized → failed
    """

    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("parsing", "Parsing"),
        ("ready_to_synthesize", "Ready to Synthesize"),
        ("synthesized", "Synthesized"),
        ("failed", "Failed"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="planner_upload_sessions",
    )
    conversation = models.ForeignKey(
        Conversation,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="upload_sessions",
    )
    domain = models.CharField(max_length=100, blank=True, default="")
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default="pending")
    error = models.TextField(blank=True, default="")

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    synthesized_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "status"], name="idx_planner_upload_sess_status"),
        ]

    def __str__(self):
        return f"UploadSession {self.id} ({self.status})"


class UploadedDocument(models.Model):
    """
    A single artifact uploaded into an UploadSession.
    """

    STATUS_CHOICES = [
        ("queued", "Queued"),
        ("parsing", "Parsing"),
        ("parsed", "Parsed"),
        ("failed", "Failed"),
    ]

    DOC_TYPE_CHOICES = [
        ("pdf", "PDF"),
        ("image", "Image"),
        ("bpmn", "BPMN"),
        ("vsdx", "Visio"),
        ("celonis_csv", "Celonis CSV"),
        ("celonis_xlsx", "Celonis XLSX"),
        ("celonis_json", "Celonis JSON"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    session = models.ForeignKey(
        UploadSession,
        on_delete=models.CASCADE,
        related_name="documents",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="planner_uploaded_docs",
    )

    filename = models.CharField(max_length=512)
    mime_type = models.CharField(max_length=255, blank=True, default="")
    size_bytes = models.IntegerField(default=0)
    file_path = models.CharField(max_length=1024)
    content_sha256 = models.CharField(max_length=64, blank=True, null=True, db_index=True)

    doc_type = models.CharField(max_length=20, choices=DOC_TYPE_CHOICES)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="queued")
    parse_error = models.TextField(blank=True, default="")

    extracted = models.JSONField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    parsed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["created_at"]
        indexes = [
            models.Index(fields=["session", "status"], name="idx_planner_doc_sess_status"),
            models.Index(fields=["status", "updated_at"], name="idx_planner_doc_status_upd"),
        ]

    def __str__(self):
        return f"{self.filename} ({self.status})"


class UploadIdempotencyKey(models.Model):
    """
    Deduplicates upload retries. Maps (user, session, key) → doc_id.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="planner_upload_idempotency",
    )
    session = models.ForeignKey(UploadSession, on_delete=models.CASCADE)
    key = models.CharField(max_length=255)
    doc_id = models.UUIDField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [("user", "session", "key")]

    def __str__(self):
        return f"Idempotency({self.key}) → {self.doc_id}"


# ---------------------------------------------------------------------------
# Background job queues
# ---------------------------------------------------------------------------


class EmbeddingJob(models.Model):
    """
    Outbox row for blueprint-into-vector-index ingestion.
    Statuses: pending → in_progress → done | failed
    """

    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("in_progress", "In Progress"),
        ("done", "Done"),
        ("failed", "Failed"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    session = models.ForeignKey(
        UploadSession,
        on_delete=models.CASCADE,
        related_name="embedding_jobs",
    )
    conversation = models.ForeignKey(
        Conversation,
        on_delete=models.CASCADE,
        related_name="embedding_jobs",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="planner_embedding_jobs",
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")
    attempts = models.IntegerField(default=0)
    last_error = models.TextField(blank=True, default="")

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["status", "updated_at"], name="idx_planner_emb_status_upd"),
        ]

    def __str__(self):
        return f"EmbeddingJob {self.id} ({self.status})"


class ParseJob(models.Model):
    """
    Outbox row for the upload parser worker.
    One row per UploadedDocument. Statuses: pending → in_progress → done | failed
    """

    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("in_progress", "In Progress"),
        ("done", "Done"),
        ("failed", "Failed"),
    ]

    ERROR_KIND_CHOICES = [
        ("transient", "Transient"),
        ("permanent", "Permanent"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    document = models.OneToOneField(
        UploadedDocument,
        on_delete=models.CASCADE,
        related_name="parse_job",
    )
    session = models.ForeignKey(
        UploadSession,
        on_delete=models.CASCADE,
        related_name="parse_jobs",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="planner_parse_jobs",
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")
    attempts = models.IntegerField(default=0)
    max_attempts = models.IntegerField(default=5)
    last_error = models.TextField(blank=True, default="")
    last_error_kind = models.CharField(
        max_length=20, choices=ERROR_KIND_CHOICES, blank=True, default=""
    )
    # Earliest time this job may be re-claimed. Set when a transient failure
    # requeues the job (now + exponential backoff); NULL means immediately
    # claimable. Prevents the drain loop from burning all attempts in
    # milliseconds on a transient blob/VLM failure.
    next_retry_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["status", "updated_at"], name="idx_planner_parse_status_upd"),
        ]

    def __str__(self):
        return f"ParseJob {self.id} ({self.status})"


# ---------------------------------------------------------------------------
# PlannerExport — audit trail for Planner -> Orchestrator exports
# ---------------------------------------------------------------------------


class PlannerExport(models.Model):
    """One row per successful export of a Reimagined blueprint to an
    Orchestrator Recipe.

    recipe_id is a plain int, not a cross-app FK to recipes.Recipe: the
    recipes app has (and should keep) zero dependency on planner, so this
    keeps the dependency direction one-directional (planner -> recipes,
    service-layer only). The row survives the Recipe/Conversation it
    references being deleted, which is the point of an audit trail.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    conversation = models.ForeignKey(
        Conversation,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="orchestrator_exports",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="planner_orchestrator_exports",
    )
    recipe_id = models.IntegerField()
    recipe_name = models.CharField(max_length=200)
    blueprint_snapshot = models.JSONField()
    mapped_workflow_snapshot = models.JSONField()
    warnings = models.JSONField(default=list, blank=True)
    decision_nodes_mapped = models.JSONField(default=list, blank=True)
    loop_nodes_mapped = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=["conversation", "created_at"], name="idx_planner_export_conv_ts"),
            models.Index(fields=["recipe_id"], name="idx_planner_export_recipe"),
        ]

    def __str__(self):
        return f"PlannerExport {self.id} -> Recipe {self.recipe_id}"


# ---------------------------------------------------------------------------
# ImplementationPattern — learnt patterns for continuous improvement
# ---------------------------------------------------------------------------


class ImplementationPattern(models.Model):
    """Captures successful implementation patterns for continuous learning."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="planner_patterns",
    )
    domain = models.CharField(max_length=100, db_index=True)
    pattern_type = models.CharField(max_length=50)  # process_design, agent_config, integration

    pattern_data = models.JSONField(default=dict)
    success_metrics = models.JSONField(null=True, blank=True)

    # Learning metrics
    success_rate = models.FloatField(default=0.0)
    times_used = models.IntegerField(default=1)
    times_successful = models.IntegerField(default=0)
    avg_roi = models.FloatField(null=True, blank=True)
    avg_implementation_days = models.IntegerField(null=True, blank=True)

    # Sharing
    is_shareable = models.BooleanField(default=False)
    is_template = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["domain", "pattern_type"], name="idx_planner_pattern_domain"),
        ]

    def __str__(self):
        return f"{self.pattern_type} ({self.domain})"
