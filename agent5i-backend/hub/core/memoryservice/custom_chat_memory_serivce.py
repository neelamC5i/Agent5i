from asgiref.sync import sync_to_async
from django.db import close_old_connections, transaction
from agents.models import UserMemory,ChatHistory
from django.db.models import Q
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage, BaseMessage
import json

CHAT_LIMIT = 20

async def summarize_messages(self, messages: list[dict], old_summary: str = "") -> str:
    """
    Summarize messages into long-term memory, avoiding repeats from old_summary.
    """

    # Convert filtered messages into text for LLM
    new_text = "\n".join([f"{m['role']}: {m['content']}" for m in messages])

    prompt = f"""
        Summarize the following conversation briefly so it can be used as long-term memory.
        Keep important facts, user preferences, goals, and context.
        Avoid repeating information already in the previous summary.

        Old summary:
        {old_summary or ''}

        New messages:
        {new_text}
        """

    if hasattr(self, 'agent_graph') and self.agent_graph is not None:
        response = await self.agent_graph.ainvoke(
            {"messages": [{"role": "user", "content": prompt}]}
        )
        return response["messages"][-1].content.strip()
    else:
        response = await self.main_llm.ainvoke([HumanMessage(content=prompt)])
        return response.content.strip()



@sync_to_async
def get_chat_memory(user_id, tab_id,agent_name):
    """
    Load memory for LLM.

    Returns:
    {
        summary: str | None,
        history: last 20 messages,
        full_history: entire conversation (for UI)
    }
    """
    close_old_connections()
    try:
        obj = ChatHistory.objects.get(user_id=user_id, tab_id=tab_id,agent_name=agent_name)

        return {
            "summary": obj.chat_summary,
            "history": obj.current_chat_history,
            "full_history": obj.chat_history,
        }

    except ChatHistory.DoesNotExist:
        return {
            "summary": None,
            "history": [],
            "full_history": [],
        }
        
        
@sync_to_async
def save_chat_to_db(
    user_id,
    tab_id,
    agent_name,
    user_msg,
    new_messages,
    summary=None,
    reset_window=False,
    file_path=None,
):
    close_old_connections()
    with transaction.atomic():
        obj, _ = ChatHistory.objects.get_or_create(
            user_id=user_id,
            tab_id=tab_id,
            agent_name=agent_name,
            defaults={
                "chat_history": [],
                "current_chat_history": [],
                "chat_len": 0,
                "chat_summary": None,
            }
        )

   
        obj.chat_history.extend(new_messages)
    
    
        if user_msg:
            obj.tab_name = user_msg[:200]
        
        if reset_window:
            obj.current_chat_history = []
            obj.chat_len = 0

        else:
            obj.current_chat_history.extend(new_messages)
            obj.chat_len = len(obj.current_chat_history)
    
        if summary:
            obj.chat_summary = summary
        
        if file_path:
            obj.file_path = file_path

        obj.save()
    
    
async def save_chat(self, user_id, tab_id, agent_name, user_msg, ai_msg, file_path=None, file_names=None):

    user_entry = {"role": "user", "content": user_msg}
    if file_names:
        user_entry["file_names"] = file_names

    new_messages = [
        user_entry,
        {"role": "ai", "content": ai_msg},
    ]

    memory = await get_chat_memory(user_id, tab_id,agent_name)

    current_history = memory["history"] + new_messages

    summary = None
    reset_window = False

    if len(current_history) > CHAT_LIMIT:

        messages_to_summarize = current_history
        
        
        new_summary = await summarize_messages(self, messages_to_summarize,memory["summary"])
        

        if new_summary and new_summary.strip():

            summary = new_summary

            reset_window = True

    await save_chat_to_db(
        user_id=user_id,
        tab_id=tab_id,
        agent_name=agent_name,
        user_msg=user_msg,
        new_messages=new_messages,
        summary=summary,
        reset_window=reset_window,
        file_path = file_path,
    )


def buildin_agents_parse_chat_history(history: list, summary: str | None = None) -> list[BaseMessage]:
        """
        Convert DB chat format → LangChain messages.

        DB format:
        {"role": "user" | "ai", "content": "..."}
        """

        messages: list[BaseMessage] = []


        for msg in history:
            role = msg.get("role")
            content = msg.get("content", "")

            if role == "user":
                messages.append(HumanMessage(content=content))

            elif role == "ai":
                messages.append(AIMessage(content=content))

        return messages
  
  
  
def build_messages_from_memory(memory: dict, memories: str | None = None) -> list:
    """
    Build the messages list to pass to the agent, combining:
      - conversation summary (if any)
      - user long-term memories (if any)
      - recent chat history

    All history/memory is packed into a single SystemMessage labeled as
    read-only context so the LLM does NOT trigger tools from it.
    The current user input should be appended as a HumanMessage by the caller.
    """
    parts = []

    if memory["summary"]:
        parts.append(f"[SUMMARIZED MEMORY]\n{memory['summary']}")

    if memories:
        parts.append(f"[LONG-TERM USER MEMORY]\n{memories}")

    recent = buildin_agents_parse_chat_history(memory["history"])
    if recent:
        history_text = "\n".join(
            f"{'User' if isinstance(m, HumanMessage) else 'Assistant'}: {m.content}"
            for m in recent
        )
        parts.append(
            f"[RECENT CHAT HISTORY - READ ONLY. These are PAST completed exchanges. "
            f"Do NOT repeat, redo, or infer any tool calls from this history. "
            f"Tools must ONLY be triggered by [CURRENT USER INPUT].]\n{history_text}"
        )

    messages: list[BaseMessage] = []
    if parts:
        full_context = "\n\n".join(parts)
        messages.append(SystemMessage(
            content=(
                "[CONVERSATION CONTEXT]\n\n"
                f"{full_context}"
            )
        ))

    return messages


# ── NEW: Extract tool calls and fetch updated memories ───────────────────────

MEMORY_TOOLS = {"AgentMultitool", "UserMultitool"}


async def extract_tools_and_update_memories(
    response: dict,
    user_id: str,
    agent_name: str,
) -> str | None:
    """
    After agent invocation:
      1. Collect the names of every tool that was called.
      2. If any memory-related tool was used, fetch the latest UserMemory rows
         and return them as a formatted string.
      3. Return None if no memory tools were called.
    """
    tools_called = []
    for msg in response.get("messages", []):
        if hasattr(msg, "tool_calls") and msg.tool_calls:
            for tool_call in msg.tool_calls:
                tools_called.append(tool_call["name"])

    print(f"tools_called: {tools_called}")

    if not any(tool in MEMORY_TOOLS for tool in tools_called):
        return None
    
    
    @sync_to_async
    def fetch_memories():
        close_old_connections()
        memories_qs = (
            UserMemory.objects
            .filter(user=user_id)
            .filter(Q(agent_name=agent_name) | Q(agent_name__isnull=True))
            .values_list("memories", flat=True)
        )
        # Split all memory strings into lines, flatten, and deduplicate by substring
        all_lines = []
        for mem in memories_qs:
            for line in str(mem).split("\n"):
                line = line.strip()
                if line:
                    all_lines.append(line)
        # Remove duplicates and substrings
        unique_lines = set(all_lines)
        filtered_lines = set(unique_lines)
        for line in unique_lines:
            for other in unique_lines:
                if line != other and line in other:
                    if len(line) < len(other):
                        filtered_lines.discard(line)
        return "User memory: " + "\n".join(sorted(filtered_lines))

    updated_memories = await fetch_memories()
    print(f"updated_memories: {updated_memories}")
    return updated_memories
