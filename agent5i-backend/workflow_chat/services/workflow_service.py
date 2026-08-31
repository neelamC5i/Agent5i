"""
WorkflowService - Service for manipulating workflow JSON structures.

This service provides methods to add nodes, connect nodes, and manage
workflow JSON structures used by the workflow builder chat API.
"""

import copy
from typing import Dict, List, Any, Optional


class WorkflowService:
    """
    Service class for workflow JSON manipulation.
    All methods are static and operate on workflow dictionaries.
    """
    
    # Default node dimensions
    DEFAULT_NODE_WIDTH = 280
    DEFAULT_NODE_HEIGHT = 96
    
    # Position spacing for auto-layout
    HORIZONTAL_SPACING = 350
    VERTICAL_SPACING = 150
    START_X = 100
    START_Y = 100

    EXECUTION_NODE_TYPES = {"agents", "tools", "for-loop-start", "for-loop-end"}

    @staticmethod
    def _is_execution_node(node: Dict[str, Any]) -> bool:
        return node.get("data", {}).get("type") in WorkflowService.EXECUTION_NODE_TYPES

    @staticmethod
    def _execution_nodes_sorted(workflow: Dict[str, Any]) -> List[Dict[str, Any]]:
        nodes = [
            node for node in workflow.get("nodes", [])
            if WorkflowService._is_execution_node(node)
        ]
        return sorted(nodes, key=lambda node: node.get("data", {}).get("step", 0))

    @staticmethod
    def _auto_connect_previous(
        workflow: Dict[str, Any],
        new_node_id: str,
    ) -> Dict[str, Any]:
        """Connect the newest node to the previous execution node by step order."""
        execution_nodes = WorkflowService._execution_nodes_sorted(workflow)
        previous_id = None
        for node in execution_nodes:
            if str(node.get("id")) == str(new_node_id):
                break
            previous_id = node.get("id")

        if previous_id is not None and str(previous_id) != str(new_node_id):
            return WorkflowService.connect_nodes(workflow, str(previous_id), str(new_node_id))
        return workflow

    @staticmethod
    def ensure_sequential_edges(workflow: Dict[str, Any]) -> Dict[str, Any]:
        """Connect orphan execution nodes to their predecessor (by step order).

        Only nodes with no incoming edge are auto-connected, so deliberate
        fan-in/fan-out topologies built via connect_nodes are left intact.
        """
        workflow = copy.deepcopy(workflow)
        execution_nodes = WorkflowService._execution_nodes_sorted(workflow)
        for index in range(1, len(execution_nodes)):
            source_id = str(execution_nodes[index - 1]["id"])
            target_id = str(execution_nodes[index]["id"])
            has_incoming = any(
                str(edge.get("target")) == target_id
                for edge in workflow.get("edges", [])
            )
            if not has_incoming:
                workflow = WorkflowService.connect_nodes(workflow, source_id, target_id)
        return workflow
    
    @staticmethod
    def get_empty_workflow() -> Dict[str, Any]:
        """Return an empty workflow structure."""
        return {
            "nodes": [],
            "edges": [],
            "stickyNotes": []
        }
    
    @staticmethod
    def get_next_node_id(workflow: Dict[str, Any]) -> str:
        """
        Get the next available node ID.
        
        Args:
            workflow: The workflow dictionary
            
        Returns:
            The next available node ID as a string
        """
        nodes = workflow.get("nodes", [])
        if not nodes:
            return "1"
        
        # Find the maximum numeric ID
        max_id = 0
        for node in nodes:
            try:
                node_id = int(node.get("id", "0"))
                max_id = max(max_id, node_id)
            except (ValueError, TypeError):
                continue
        
        return str(max_id + 1)
    
    @staticmethod
    def get_next_step(workflow: Dict[str, Any]) -> int:
        """
        Get the next step number for a node.
        
        Args:
            workflow: The workflow dictionary
            
        Returns:
            The next step number
        """
        nodes = workflow.get("nodes", [])
        if not nodes:
            return 1
        
        max_step = 0
        for node in nodes:
            step = node.get("data", {}).get("step", 0)
            max_step = max(max_step, step)
        
        return max_step + 1
    
    @staticmethod
    def calculate_position(workflow: Dict[str, Any]) -> Dict[str, float]:
        """
        Calculate the position for a new node based on existing nodes.
        Places nodes in a grid pattern.
        
        Args:
            workflow: The workflow dictionary
            
        Returns:
            Position dictionary with x and y coordinates
        """
        nodes = workflow.get("nodes", [])
        if not nodes:
            return {"x": WorkflowService.START_X, "y": WorkflowService.START_Y}
        
        # Find the rightmost node position
        max_x = WorkflowService.START_X
        corresponding_y = WorkflowService.START_Y
        
        for node in nodes:
            pos = node.get("position", {})
            x = pos.get("x", 0)
            if x >= max_x:
                max_x = x
                corresponding_y = pos.get("y", WorkflowService.START_Y)
        
        # Place new node to the right of the rightmost node
        return {
            "x": max_x + WorkflowService.HORIZONTAL_SPACING,
            "y": corresponding_y
        }
    
    @staticmethod
    def add_agent_node(
        workflow: Dict[str, Any],
        name: str,
        system_prompt: str,
        description: str = "",
        tools: Optional[List[str]] = None,
        output_type: Optional[List[Dict[str, str]]] = None,
        input_params: Optional[List[Dict[str, Any]]] = None,
        rules: Optional[List[Dict[str, str]]] = None,
        model: str = "gpt-5.1-chat"
    ) -> Dict[str, Any]:
        """
        Add an AI agent node to the workflow.
        
        Args:
            workflow: The workflow dictionary to modify
            name: Name of the agent
            system_prompt: The system prompt for the agent
            description: Description of what the agent does
            tools: List of tool names the agent can use
            output_type: List of output field definitions
            input_params: List of input parameter definitions
            rules: List of rules for the agent
            model: LLM model to use
            
        Returns:
            The modified workflow dictionary with the new node added
        """
        workflow = copy.deepcopy(workflow)
        
        node_id = WorkflowService.get_next_node_id(workflow)
        step = WorkflowService.get_next_step(workflow)
        position = WorkflowService.calculate_position(workflow)
        
        # Build default input_params if not provided
        if input_params is None:
            input_params = [
                {
                    "name": "model",
                    "input": model,
                    "title": "LLM Model",
                    "values": ["gpt-5.1-chat", "gpt-4o", "gpt-4o-mini", "gpt-4.1"],
                    "field_type": "dropdown"
                }
            ]
        
        # Build default output_type if not provided
        if output_type is None:
            output_type = [
                {
                    "outputKey": "output",
                    "outputKeyType": "str",
                    "outputDescription": "The agent's response"
                }
            ]
        
        node = {
            "id": node_id,
            "type": "custom",
            "position": position,
            "measured": {
                "width": WorkflowService.DEFAULT_NODE_WIDTH,
                "height": WorkflowService.DEFAULT_NODE_HEIGHT
            },
            "dragging": False,
            "selected": False,
            "data": {
                "id": int(node_id),
                "name": name,
                "step": step,
                "type": "agents",
                "agent_type": "custom-agent",
                "status": "inactive",
                "interrupt": False,
                "is_deleted": False,
                "evaluatorSwitch": False,
                "description": description,
                "system_prompt": system_prompt,
                "user_input": "",
                "tools": tools or [],
                "rules": rules or [],
                "input_params": input_params,
                "output_params": [],
                "outputType": output_type,
                "image_url": ""
            }
        }
        
        workflow["nodes"].append(node)
        workflow = WorkflowService._auto_connect_previous(workflow, node_id)
        return workflow
    
    @staticmethod
    def add_tool_node(
        workflow: Dict[str, Any],
        tool_name: str,
        description: str = "",
        input_params: Optional[List[Dict[str, Any]]] = None,
        output_params: Optional[List[Dict[str, Any]]] = None,
        db_id: Optional[int] = None,
        status: str = "approved",
        image_url: str = "",
    ) -> Dict[str, Any]:
        """
        Add a toolkit tool node to the workflow.

        Args:
            workflow: The workflow dictionary to modify
            tool_name: Name of the tool (e.g., "SendEmailTool", "LoadCsvTool")
            description: Description of the tool
            input_params: List of input parameter definitions (already resolved by caller)
            output_params: List of output parameter definitions (from DB; defaults to [])
            db_id: The tool's DB primary key (used as data.id for UI consistency)
            status: Tool status from DB (e.g. "approved")
            image_url: Tool icon URL from DB

        Returns:
            The modified workflow dictionary with the new tool node added
        """
        workflow = copy.deepcopy(workflow)

        node_id = WorkflowService.get_next_node_id(workflow)
        step = WorkflowService.get_next_step(workflow)
        position = WorkflowService.calculate_position(workflow)

        if input_params is None:
            input_params = [
                {
                    "name": "input",
                    "input": "",
                    "title": "Input",
                    "field_type": "text",
                    "description": "Input for the tool",
                    "placeholder": "Enter input or use #N to reference previous step",
                }
            ]

        node = {
            "id": node_id,
            "type": "custom",
            "position": position,
            "measured": {
                "width": WorkflowService.DEFAULT_NODE_WIDTH,
                "height": WorkflowService.DEFAULT_NODE_HEIGHT,
            },
            "dragging": False,
            "selected": False,
            "data": {
                "id": db_id if db_id is not None else int(node_id),
                "name": tool_name,
                "step": step,
                "type": "tools",
                "status": status,
                "is_deleted": False,
                "custom_built": False,
                "interrupt": False,
                "user_input": "",
                "description": description or f"Tool node for {tool_name}",
                "input_params": input_params,
                "output_params": output_params if output_params is not None else [],
                "image_url": image_url,
            },
        }

        workflow["nodes"].append(node)
        workflow = WorkflowService._auto_connect_previous(workflow, node_id)
        return workflow
    
    @staticmethod
    def connect_nodes(
        workflow: Dict[str, Any],
        source_id: str,
        target_id: str
    ) -> Dict[str, Any]:
        """
        Create an edge connecting two nodes.
        
        Args:
            workflow: The workflow dictionary to modify
            source_id: ID of the source node
            target_id: ID of the target node
            
        Returns:
            The modified workflow dictionary with the new edge added
            
        Raises:
            ValueError: If source or target node doesn't exist
        """
        workflow = copy.deepcopy(workflow)
        
        # Validate that both nodes exist
        node_ids = {node["id"] for node in workflow.get("nodes", [])}
        if source_id not in node_ids:
            raise ValueError(f"Source node with ID '{source_id}' not found in workflow")
        if target_id not in node_ids:
            raise ValueError(f"Target node with ID '{target_id}' not found in workflow")
        
        # Check if edge already exists
        for edge in workflow.get("edges", []):
            if edge["source"] == source_id and edge["target"] == target_id:
                # Edge already exists, return unchanged
                return workflow
        
        # Create the edge
        edge_id = f"xy-edge__{source_id}a-{target_id}b"
        edge = {
            "id": edge_id,
            "type": "custom-edge",
            "source": source_id,
            "target": target_id,
            "sourceHandle": "a",
            "targetHandle": "b",
            "animated": True,
            "selected": False
        }
        
        workflow["edges"].append(edge)
        return workflow
    
    @staticmethod
    def _summarize_sticky_note(note: Dict[str, Any]) -> str:
        """Format one sticky note for workflow summaries."""
        data = note.get("data") or {}
        note_id = note.get("id", "?")
        title = (data.get("title") or data.get("name") or "").strip()
        body = (data.get("label") or data.get("description") or "").strip()
        if len(body) > 300:
            body = body[:297] + "..."
        pos = note.get("position") or {}
        pos_str = ""
        if pos:
            pos_str = f", position=(x={int(pos.get('x', 0))}, y={int(pos.get('y', 0))})"
        label_parts = []
        if title:
            label_parts.append(f"title={title!r}")
        if body:
            label_parts.append(f"text={body!r}")
        detail = ", ".join(label_parts) if label_parts else "empty"
        return f"  - Sticky note {note_id}: {detail}{pos_str}"

    @staticmethod
    def find_node_by_step(workflow: Dict[str, Any], step: int) -> Optional[Dict[str, Any]]:
        """Return the execution node whose data.step matches step."""
        for node in workflow.get("nodes", []):
            if node.get("data", {}).get("step") == step:
                return node
        return None

    @staticmethod
    def find_node_by_id(workflow: Dict[str, Any], node_id: str) -> Optional[Dict[str, Any]]:
        for node in workflow.get("nodes", []):
            if str(node.get("id")) == str(node_id):
                return node
        return None

    @staticmethod
    def _next_sticky_note_id(workflow: Dict[str, Any]) -> str:
        existing = {n.get("id", "") for n in workflow.get("stickyNotes", [])}
        i = 1
        while True:
            candidate = f"note-{i}"
            if candidate not in existing:
                return candidate
            i += 1

    @staticmethod
    def _sticky_note_position(
        workflow: Dict[str, Any],
        near_step: Optional[int] = None,
        near_node_id: Optional[str] = None,
    ) -> Dict[str, float]:
        """Place a sticky note beside a node or after the last note."""
        target = None
        if near_node_id:
            target = WorkflowService.find_node_by_id(workflow, near_node_id)
        elif near_step is not None:
            target = WorkflowService.find_node_by_step(workflow, near_step)

        if target and target.get("position"):
            pos = target["position"]
            return {
                "x": float(pos.get("x", 0)) + 320,
                "y": float(pos.get("y", 0)),
            }

        notes = workflow.get("stickyNotes", [])
        if notes:
            last_pos = notes[-1].get("position", {"x": 30, "y": 30})
            return {
                "x": float(last_pos.get("x", 30)) + 200,
                "y": float(last_pos.get("y", 30)) + 100,
            }
        return {"x": 30.0, "y": 30.0}

    @staticmethod
    def add_sticky_note(
        workflow: Dict[str, Any],
        title: str,
        text: str,
        near_step: Optional[int] = None,
        near_node_id: Optional[str] = None,
        bg_color: str = "#f0f0f0",
        note_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Append a canvas sticky note (not an execution node)."""
        workflow = copy.deepcopy(workflow)
        notes = workflow.setdefault("stickyNotes", [])
        new_id = note_id or WorkflowService._next_sticky_note_id(workflow)
        if any(n.get("id") == new_id for n in notes):
            new_id = WorkflowService._next_sticky_note_id(workflow)

        notes.append({
            "id": new_id,
            "type": "sticky-note",
            "position": WorkflowService._sticky_note_position(
                workflow, near_step=near_step, near_node_id=near_node_id
            ),
            "zIndex": -1,
            "selected": False,
            "data": {
                "name": "Sticky Note",
                "type": "sticky-note",
                "title": title,
                "label": text,
                "description": "",
                "bgColor": bg_color,
                "image_url": "",
            },
        })
        return workflow

    @staticmethod
    def edit_sticky_note(
        workflow: Dict[str, Any],
        note_id: str,
        title: Optional[str] = None,
        text: Optional[str] = None,
        bg_color: Optional[str] = None,
    ) -> Dict[str, Any]:
        workflow = copy.deepcopy(workflow)
        for note in workflow.get("stickyNotes", []):
            if note.get("id") != note_id:
                continue
            data = note.setdefault("data", {})
            if title is not None:
                data["title"] = title
            if text is not None:
                data["label"] = text
            if bg_color is not None:
                data["bgColor"] = bg_color
            return workflow
        raise ValueError(f"Sticky note '{note_id}' not found")

    @staticmethod
    def delete_sticky_note(workflow: Dict[str, Any], note_id: str) -> Dict[str, Any]:
        workflow = copy.deepcopy(workflow)
        notes = workflow.get("stickyNotes", [])
        filtered = [n for n in notes if n.get("id") != note_id]
        if len(filtered) == len(notes):
            raise ValueError(f"Sticky note '{note_id}' not found")
        workflow["stickyNotes"] = filtered
        return workflow

    @staticmethod
    def get_workflow_summary(workflow: Dict[str, Any]) -> str:
        """
        Get a human-readable summary of the workflow.
        
        Args:
            workflow: The workflow dictionary
            
        Returns:
            A string summary of the workflow
        """
        nodes = workflow.get("nodes", [])
        edges = workflow.get("edges", [])
        sticky_notes = workflow.get("stickyNotes") or workflow.get("sticky_notes") or []

        if not nodes and not sticky_notes:
            return "Empty workflow with no nodes or sticky notes."

        summary_parts: List[str] = []

        if nodes:
            summary_parts.append(
                f"Workflow has {len(nodes)} node(s) and {len(edges)} connection(s):\n"
            )
            for node in nodes:
                data = node.get("data", {})
                node_id = node.get("id", "?")
                name = data.get("name", "Unnamed")
                node_type = data.get("type", "unknown")
                step = data.get("step", "?")

                pos = node.get("position") or {}
                pos_str = ""
                if pos:
                    pos_str = f" at (x={int(pos.get('x', 0))}, y={int(pos.get('y', 0))})"

                if node_type == "agents":
                    tools = data.get("tools", [])
                    tools_str = f" (tools: {', '.join(tools)})" if tools else ""
                    summary_parts.append(
                        f"  - Node {node_id} (Step {step}): Agent '{name}'{tools_str}{pos_str}"
                    )
                else:
                    summary_parts.append(
                        f"  - Node {node_id} (Step {step}): Tool '{name}'{pos_str}"
                    )

            if edges:
                summary_parts.append("\nConnections:")
                for edge in edges:
                    summary_parts.append(
                        f"  - Node {edge['source']} -> Node {edge['target']}"
                    )
        else:
            summary_parts.append("Workflow has no execution nodes yet.")

        if sticky_notes:
            summary_parts.append(
                f"\nSticky notes ({len(sticky_notes)} annotation(s) on the canvas — "
                "not part of the execution graph, used for documentation/comments):"
            )
            for note in sticky_notes:
                summary_parts.append(WorkflowService._summarize_sticky_note(note))

        return "\n".join(summary_parts)
    
    @staticmethod
    def delete_node(
        workflow: Dict[str, Any],
        node_id: str,
    ) -> Dict[str, Any]:
        """
        Delete a node and all edges connected to it.

        Args:
            workflow: The workflow dictionary to modify
            node_id: ID of the node to delete

        Returns:
            The modified workflow dictionary

        Raises:
            ValueError: If the node doesn't exist
        """
        workflow = copy.deepcopy(workflow)

        node_ids = {node["id"] for node in workflow.get("nodes", [])}
        if node_id not in node_ids:
            raise ValueError(f"Node with ID '{node_id}' not found in workflow")

        workflow["nodes"] = [n for n in workflow["nodes"] if n["id"] != node_id]
        workflow["edges"] = [
            e for e in workflow.get("edges", [])
            if e["source"] != node_id and e["target"] != node_id
        ]
        return workflow

    @staticmethod
    def add_for_loop(
        workflow: Dict[str, Any],
        looping_steps: List[int],
        data_input: str = "",
    ) -> Dict[str, Any]:
        """
        Add a for-loop start/end node pair to the workflow.

        The start node has type ``for-loop-start`` with ``loopingSteps`` listing
        the step numbers that should execute once per iteration.  The end node
        has type ``for-loop-end`` and is placed immediately after the start.

        Args:
            workflow: The workflow dictionary to modify
            looping_steps: Step numbers of existing nodes to iterate over
            data_input: Value or ``#N`` reference providing the list to loop over

        Returns:
            The modified workflow dictionary
        """
        workflow = copy.deepcopy(workflow)

        start_id = WorkflowService.get_next_node_id(workflow)
        start_step = WorkflowService.get_next_step(workflow)
        position = WorkflowService.calculate_position(workflow)

        start_node = {
            "id": start_id,
            "type": "custom",
            "position": position,
            "measured": {
                "width": WorkflowService.DEFAULT_NODE_WIDTH,
                "height": WorkflowService.DEFAULT_NODE_HEIGHT,
            },
            "dragging": False,
            "selected": False,
            "data": {
                "id": int(start_id),
                "name": "For Loop",
                "step": start_step,
                "type": "for-loop-start",
                "status": "inactive",
                "is_deleted": False,
                "loopingSteps": looping_steps,
                "input_params": [
                    {
                        "name": "data",
                        "input": data_input,
                        "title": "Data",
                        "field_type": "text",
                        "description": "List/array to iterate over (use #N to reference a previous step)",
                        "placeholder": "#1",
                    }
                ],
                "description": "Loop over each item in the input data",
                "image_url": "",
            },
        }
        workflow["nodes"].append(start_node)

        end_id = WorkflowService.get_next_node_id(workflow)
        end_step = WorkflowService.get_next_step(workflow)
        end_position = WorkflowService.calculate_position(workflow)

        end_node = {
            "id": end_id,
            "type": "custom",
            "position": end_position,
            "measured": {
                "width": WorkflowService.DEFAULT_NODE_WIDTH,
                "height": WorkflowService.DEFAULT_NODE_HEIGHT,
            },
            "dragging": False,
            "selected": False,
            "data": {
                "id": int(end_id),
                "name": "Loop End",
                "step": end_step,
                "type": "for-loop-end",
                "status": "inactive",
                "is_deleted": False,
                "description": "End of the for-loop block",
                "image_url": "",
            },
        }
        workflow["nodes"].append(end_node)

        workflow = WorkflowService._auto_connect_previous(workflow, start_id)
        workflow = WorkflowService.connect_nodes(workflow, start_id, end_id)
        return workflow

    @staticmethod
    def add_filter_condition(
        workflow: Dict[str, Any],
        node_id: str,
        source_step: int,
        field: str,
        operator: str,
        value: Any,
    ) -> Dict[str, Any]:
        """
        Attach a data-filter condition to an existing node.

        At execution time the engine filters the output of ``source_step``
        before it is consumed by this node.

        Args:
            workflow: The workflow dictionary to modify
            node_id: ID of the node to attach the filter to
            source_step: Step number whose output should be filtered
            field: Dot-separated field path inside each item (e.g. ``"status"``)
            operator: Comparison operator (==, !=, >, <, >=, <=)
            value: Value to compare against

        Returns:
            The modified workflow dictionary

        Raises:
            ValueError: If the node doesn't exist
        """
        workflow = copy.deepcopy(workflow)

        target = None
        for node in workflow.get("nodes", []):
            if node["id"] == node_id:
                target = node
                break

        if target is None:
            raise ValueError(f"Node with ID '{node_id}' not found in workflow")

        data = target.setdefault("data", {})
        conditions = data.setdefault("conditions", [])

        conditions.append({
            "filter_type": "data",
            "source_step": source_step,
            "field": field,
            "operator": operator,
            "value": value,
        })

        return workflow

    @staticmethod
    def edit_node(
        workflow: Dict[str, Any],
        node_id: str,
        step: Optional[int] = None,
        description: Optional[str] = None,
        system_prompt: Optional[str] = None,
        tools: Optional[List[str]] = None,
        model: Optional[str] = None,
        input_params: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        """
        Edit properties of an existing node.

        Only the fields that are not None will be updated. For agent nodes
        you can change step, description, system_prompt, tools, and model.
        For tool nodes you can change step, description, and input_params.

        Args:
            workflow: The workflow dictionary to modify
            node_id: ID of the node to edit
            step: New step number for the node
            description: New description
            system_prompt: New system prompt (agent nodes only)
            tools: New tools list (agent nodes only)
            model: New LLM model (agent nodes only)
            input_params: Dict of param_name → new value to patch on existing input_params

        Returns:
            The modified workflow dictionary

        Raises:
            ValueError: If the node doesn't exist
        """
        workflow = copy.deepcopy(workflow)

        target = None
        for node in workflow.get("nodes", []):
            if node["id"] == node_id:
                target = node
                break

        if target is None:
            raise ValueError(f"Node with ID '{node_id}' not found in workflow")

        data = target.setdefault("data", {})

        if step is not None:
            # Only the step (execution order) changes — node ids stay stable so
            # edges remain valid and tool nodes keep their DB id in data.id.
            # If another node already holds the requested step, swap steps.
            old_step = data.get("step")
            if step != old_step:
                for node in workflow.get("nodes", []):
                    node_data = node.get("data") or {}
                    if node is not target and node_data.get("step") == step:
                        node_data["step"] = old_step
                        break
                data["step"] = step
        if description is not None:
            data["description"] = description
        if system_prompt is not None:
            data["system_prompt"] = system_prompt
        if tools is not None:
            data["tools"] = tools
        if model is not None:
            for param in data.get("input_params", []):
                if param.get("name") == "model":
                    param["input"] = model
                    break
        if input_params is not None:
            existing = {p["name"]: p for p in data.get("input_params", [])}
            for param_name, param_value in input_params.items():
                if param_name in existing:
                    existing[param_name]["input"] = param_value
                else:
                    data.setdefault("input_params", []).append({
                        "name": param_name,
                        "input": param_value,
                        "title": param_name.replace("_", " ").title(),
                        "field_type": "text",
                        "description": "",
                        "placeholder": "",
                    })

        return workflow

    @staticmethod
    def find_node_by_name(workflow: Dict[str, Any], name: str) -> Optional[Dict[str, Any]]:
        """
        Find a node by its name.
        
        Args:
            workflow: The workflow dictionary
            name: Name to search for (case-insensitive)
            
        Returns:
            The node dictionary if found, None otherwise
        """
        name_lower = name.lower()
        for node in workflow.get("nodes", []):
            node_name = node.get("data", {}).get("name", "").lower()
            if name_lower in node_name or node_name in name_lower:
                return node
        return None
    
    @staticmethod
    def validate_workflow(workflow: Dict[str, Any]) -> Dict[str, Any]:
        """
        Validate a workflow structure.
        
        Args:
            workflow: The workflow dictionary to validate
            
        Returns:
            Dictionary with 'valid' boolean and 'errors' list
        """
        errors = []
        
        # Check required keys
        if "nodes" not in workflow:
            errors.append("Missing 'nodes' key in workflow")
        if "edges" not in workflow:
            errors.append("Missing 'edges' key in workflow")
        
        if errors:
            return {"valid": False, "errors": errors}
        
        # Validate nodes
        node_ids = set()
        for i, node in enumerate(workflow.get("nodes", [])):
            if "id" not in node:
                errors.append(f"Node at index {i} missing 'id'")
            else:
                if node["id"] in node_ids:
                    errors.append(f"Duplicate node ID: {node['id']}")
                node_ids.add(node["id"])
            
            if "data" not in node:
                errors.append(f"Node {node.get('id', i)} missing 'data'")
        
        # Validate edges reference existing nodes
        for edge in workflow.get("edges", []):
            if edge.get("source") not in node_ids:
                errors.append(f"Edge references non-existent source node: {edge.get('source')}")
            if edge.get("target") not in node_ids:
                errors.append(f"Edge references non-existent target node: {edge.get('target')}")
        
        return {"valid": len(errors) == 0, "errors": errors}

    @staticmethod
    def validate_workflow_catalog_names(
        workflow: Dict[str, Any],
        catalog: Dict[str, Any],
        known_workflow: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Validate that node tool/agent names exist in the workflow catalog.

        Args:
            workflow: Workflow JSON with nodes/edges
            catalog: Dict from get_workflow_catalog (toolkit_tools, agent_tools, mcp_tools, agents)
            known_workflow: A previously saved workflow whose names are grandfathered
                in even if they are no longer in the catalog — so editing an old
                orchestration is not blocked by retired tool/agent names.

        Returns:
            Dictionary with 'valid' boolean and 'errors' list
        """
        errors: List[str] = []
        if not catalog:
            return {"valid": True, "errors": errors}

        toolkit_names = {
            t["name"] for t in catalog.get("toolkit_tools", []) if t.get("name")
        }
        agent_tool_names = {
            t["name"] for t in catalog.get("agent_tools", []) if t.get("name")
        }
        mcp_names = {t["name"] for t in catalog.get("mcp_tools", []) if t.get("name")}
        allowed_agent_tools = agent_tool_names | mcp_names

        catalog_agent_names: set = set()
        for cat in catalog.get("agents", []):
            for agent in cat.get("agents", []):
                if agent.get("name"):
                    catalog_agent_names.add(agent["name"])

        if known_workflow:
            for node in known_workflow.get("nodes", []):
                data = node.get("data") or {}
                name = data.get("name")
                if not name:
                    continue
                if data.get("type") == "tools":
                    toolkit_names.add(name)
                elif data.get("type") == "agents":
                    catalog_agent_names.add(name)
                    allowed_agent_tools.update(data.get("tools") or [])

        for node in workflow.get("nodes", []):
            data = node.get("data") or {}
            node_id = node.get("id", "?")
            step = data.get("step", "?")
            node_type = data.get("type")
            name = data.get("name", "")

            if node_type == "tools":
                if toolkit_names and name not in toolkit_names:
                    errors.append(
                        f"Node {node_id} (step {step}): tool '{name}' is not in the toolkit catalog"
                    )
            elif node_type == "agents":
                if catalog_agent_names and name not in catalog_agent_names:
                    errors.append(
                        f"Node {node_id} (step {step}): agent '{name}' is not in the agents catalog"
                    )
                for tool_name in data.get("tools") or []:
                    if allowed_agent_tools and tool_name not in allowed_agent_tools:
                        errors.append(
                            f"Node {node_id} (step {step}): agent tool '{tool_name}' "
                            "is not in agent_tools or mcp_tools catalog"
                        )

        return {"valid": len(errors) == 0, "errors": errors}
