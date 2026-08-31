from langchain.agents.middleware import AgentMiddleware

class PIIGuardrailMiddleware(AgentMiddleware):

    def __init__(self, guardrail):
        self.guardrail = guardrail

    def before_model(self, state, **kwargs):
        print("PII before_model triggered")

        if "messages" in state:
            for msg in state["messages"]:
                if hasattr(msg, "content") and isinstance(msg.content, str):
                    msg.content = self.guardrail.process(
                        msg.content,
                        context="input"
                    )

        return state

    def after_model(self, state, **kwargs):
        print("PII after_model triggered")

        if "messages" in state:
            for msg in state["messages"]:
                if hasattr(msg, "content") and isinstance(msg.content, str):
                    msg.content = self.guardrail.process(
                        msg.content,
                        context="output"
                    )

        return state

    def after_tool(self, state, **kwargs):
        print("PII after_tool triggered")

        if "messages" in state:
            for msg in state["messages"]:
                if hasattr(msg, "content") and isinstance(msg.content, str):
                    msg.content = self.guardrail.process(
                        msg.content,
                        context="tool_result"
                    )

        return state
