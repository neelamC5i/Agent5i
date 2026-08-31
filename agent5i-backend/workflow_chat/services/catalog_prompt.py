"""
Build system-prompt sections listing available tools and agents from the workflow catalog.
"""

from typing import Any, Dict, Optional


def format_catalog_sections(catalog: Optional[Dict[str, Any]]) -> Dict[str, str]:
    """Build prompt sections from catalog (agent_tools, mcp_tools, toolkit_tools, agents)."""
    agent_tools_section = (
        "## AVAILABLE AGENT TOOLS (for agent nodes)\n"
        "When creating an agent node, give it access only to these tools "
        "(use these exact names in the tools list):\n"
    )
    toolkit_tools_section = (
        "## AVAILABLE TOOLKIT TOOLS (for tool nodes)\n"
        "These are standalone tools that can be added as nodes (use exact name for tool_name):\n"
    )
    mcp_tools_section = ""
    agents_catalog_section = ""

    if catalog:
        if catalog.get("agent_tools"):
            for t in catalog["agent_tools"]:
                agent_tools_section += f"- {t['name']}\n"
        else:
            agent_tools_section += (
                "(None configured; use add_agent_node without tools or add tools later.)\n"
            )

        if catalog.get("toolkit_tools"):
            for t in catalog["toolkit_tools"]:
                desc = (t.get("description") or "")[:120]
                params = t.get("input_params") or []
                if params:
                    param_parts = []
                    for p in params:
                        if p.get("name"):
                            ft = p.get("field_type", "text")
                            param_parts.append(f"{p['name']}({ft})")
                    toolkit_tools_section += (
                        f"- {t['name']}: {desc} | input_params: {', '.join(param_parts)}\n"
                    )
                else:
                    toolkit_tools_section += f"- {t['name']}: {desc}\n"
        else:
            toolkit_tools_section += "(None configured.)\n"

        if catalog.get("mcp_tools"):
            mcp_tools_section = (
                "## AVAILABLE MCP TOOLS (for agent nodes)\n"
                "These names can be used in the agent tools list:\n"
            )
            for t in catalog["mcp_tools"]:
                mcp_tools_section += f"- {t['name']}\n"

        if catalog.get("agents"):
            agents_catalog_section = (
                "## AVAILABLE AGENTS (for agent nodes)\n"
                "Use an exact name from this list for add_agent_node (do not invent names):\n"
            )
            for cat in catalog["agents"]:
                agent_names = [
                    a.get("name", "") for a in cat.get("agents", []) if a.get("name")
                ]
                if agent_names:
                    agents_catalog_section += (
                        f"**{cat.get('label', '')}**: " + ", ".join(agent_names) + "\n"
                    )

    return {
        "agent_tools_section": agent_tools_section,
        "toolkit_tools_section": toolkit_tools_section,
        "mcp_tools_section": mcp_tools_section,
        "agents_catalog_section": agents_catalog_section or "",
    }
