from .workflow_service import WorkflowService

__all__ = ["WorkflowService", "create_workflow_agent", "execute_workflow_chat"]


def __getattr__(name: str):
    if name == "create_workflow_agent":
        from .workflow_agent import create_workflow_agent

        return create_workflow_agent
    if name == "execute_workflow_chat":
        from .workflow_agent import execute_workflow_chat

        return execute_workflow_chat
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
