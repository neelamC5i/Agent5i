"""Upload pipeline — synthesis and gap detection for parsed documents.

Ported from the OLD FastAPI backend's ``services.upload_pipeline`` package to
restore feature parity. Provides:

  - synthesizer: merge parsed ``UploadedDocument.extracted`` payloads into one
    canonical AS-IS blueprint with lifecycle bookends.
  - gap_detector: derive clarifying questions to seed the chat refinement loop.
"""
