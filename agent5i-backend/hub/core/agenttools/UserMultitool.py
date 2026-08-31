from langchain.tools import BaseTool
from typing import Type, Optional
from pydantic import BaseModel, Field
from agents.models import UserMemory
import asyncio
from asgiref.sync import sync_to_async


class MemoryToolInput(BaseModel):
    """Input for UserMultitool memory tool."""
    intent: str = Field(description="The operation to perform: add, update, delete")
    content: Optional[str] = Field(
    default=None,
    description="""The content to add or delete.

            RULE: Always preserve the user's full natural phrasing as a complete fact.
            
            For add/store/remember/save — extract the FULL FACT, not just the value:
            - "remember my name is Pagalavan"       → content="my name is Pagalavan"
            - "save I prefer PDF exports"           → content="I prefer PDF exports"
            - "remember always reply in bullets"    → content="always reply in bullets"
            - "store my email is test@example.com"  → content="my email is test@example.com"

            For delete/forget — extract enough to identify the memory:
            - "forget my name"                      → content="name"
            - "delete my export preference"         → content="export"

            NEVER extract just a bare value like "Pagalavan". Always include context like "my name is Pagalavan".
            NEVER leave content empty for add or delete intents."""
        )
    old_content: Optional[str] = Field(
        default=None,
        description="""For update: a keyword or phrase to FIND the existing memory line.
            - "update my name to Rajagopal"         → old_content="name"
            - "change my workplace to Google"       → old_content="workplace"
            Use a keyword that identifies which memory to update."""
    )
    new_content: Optional[str] = Field(
        default=None,
        description="""For update: the COMPLETE new fact to replace the matched memory line.
            - "update my name to Rajagopal"         → new_content="my name is Rajagopal"
            - "change my workplace to Google"       → new_content="my workplace is Google"
            Always write the full fact, not just the new value."""
    )


class UserMultitool(BaseTool):
    """A single tool to add, update, or delete memories."""

    name: str = "UserMultitool"
    description: str = """
   Saves memory to GLOBAL USER profile storage.
   ONLY trigger when user uses explicit words: "remember", "save", "store", "update", "edit", "forget", "delete"
   If AgentMultitool is also available in your tools list, you MUST call it too in the same response.
   
   Trigger words mapped to intents:
   - "remember", "save", "store" → intent: add
   - "update", "edit"            → intent: update (requires old_content + new_content)
   - "forget", "delete"          → intent: delete
   
   """
   
    args_schema: Type[BaseModel] = MemoryToolInput
    user_id: Optional[str] = None
    agentname: Optional[str] = None

    def _run(
        self,
        intent: str,
        content: str = None,
        old_content: str = None,
        new_content: str = None
    ) -> str:
        return asyncio.run(self._arun(intent, content, old_content, new_content))

    async def _arun(
        self,
        intent: str,
        content: str = None,
        old_content: str = None,
        new_content: str = None
    ) -> str:
        if not self.user_id:
            return "Error: User ID not available."

        try:
            # Fetch the single entry for this user + agent
            record = await sync_to_async(
                UserMemory.objects.filter(
                    user_id=int(self.user_id),
                    agent_name=self.agentname
                ).first
            )()

            if intent == "add":
                if not content:
                    return "Error: content is required for add."

                if record:
                    # Append to existing memories
                    existing = record.memories or ""
                    # Avoid exact duplicate line
                    lines = [l.strip() for l in existing.split("\n") if l.strip()]
                    if content.strip() not in lines:
                        lines.append(content.strip())
                        record.memories = "\n".join(lines)
                        await sync_to_async(record.save)()
                        return f"Appended: {content}"
                    else:
                        return f"Memory already exists: {content}"
                else:
                    # Create first entry for this user + agent
                    await sync_to_async(UserMemory.objects.create)(
                        user_id=int(self.user_id),
                        agent_name=self.agentname,
                        memories=content.strip()
                    )
                    return f"Saved: {content}"

            elif intent == "update":
                if not old_content or not new_content:
                    return "Error: old_content and new_content are required for update."

                if not record:
                    return "No active memory found for this user and agent."

                existing = record.memories or ""
                lines = [l.strip() for l in existing.split("\n") if l.strip()]

                # Find the line containing old_content keyword
                matched_idx = None
                for i, line in enumerate(lines):
                    if old_content.strip().lower() in line.lower():
                        matched_idx = i
                        break

                if matched_idx is None:
                    return f"No memory found containing '{old_content}'. Current memories:\n{existing}"

                old_line = lines[matched_idx]
                # Replace the entire line with the new complete fact
                lines[matched_idx] = new_content.strip()
                record.memories = "\n".join(lines)
                await sync_to_async(record.save)()
                return f"Updated: '{old_line}' → '{new_content.strip()}'"
            
            elif intent == "delete":
                if not content:
                    if not record:
                        return "No memories found."
                    return f"Please specify what to delete. Current memories:\n{record.memories}"

                if not record:
                    return "No active memory found for this user and agent."

                existing = record.memories or ""
                lines = existing.split("\n")

                # Try full content match first
                matched_lines = [line for line in lines if content.strip().lower() in line.lower()]

                # If no match, try keyword-by-keyword from content
                if not matched_lines:
                    keywords = [w for w in content.strip().lower().split() if len(w) > 3]
                    for keyword in keywords:
                        matched_lines = [line for line in lines if keyword in line.lower()]
                        if matched_lines:
                            break

                if not matched_lines:
                    return f"No memory found containing '{content}'. Current memories:\n{existing}"

                # Remove matched lines
                updated_lines = [line for line in lines if line not in matched_lines]
                record.memories = "\n".join(updated_lines).strip()
                await sync_to_async(record.save)()
                return f"Deleted: {chr(10).join(matched_lines)}"


            else:
                return f"Unknown intent '{intent}'. Use: add, update, delete."


        except Exception as e:
            return f"Error processing memory operation: {str(e)}"
