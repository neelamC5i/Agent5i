# Agent5i Frontend — Feature Implementation Plan

> Features: Knowledge Base (RAG) · Real-Time Streaming · IF/ELSE Branching · HITL Approval Nodes
> Recommended order: Streaming → IF/ELSE → HITL → Knowledge Base

---

## Feature 1: Real-Time Streaming Responses

**Estimated effort:** 1 week

### New `src/app/services/streaming.ts`
```typescript
export async function* streamAgentExecution(
  payload: object
): AsyncGenerator<string> {
  const response = await fetch(`${BASE_URL}/agents/execute?stream=true`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${cookieUtils.get('access-token')}` },
    body: JSON.stringify(payload),
  });
  const reader = response.body!.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    for (const line of buffer.split('\n')) {
      if (line.startsWith('data: ')) {
        const json = JSON.parse(line.slice(6));
        if (json.token) yield json.token;
        if (json.done) return;
      }
    }
    buffer = buffer.split('\n').at(-1) ?? '';
  }
}
```

### Chat UI component (wherever `ExecuteAgent` is called)
- Replace one-shot `await fetch(...)` + `setResponse(data)` with:
  ```typescript
  for await (const token of streamAgentExecution(payload)) {
    setResponse(prev => prev + token);
  }
  ```
- Add cursor/spinner indicator while streaming; hide on completion

---

## Feature 2: IF/ELSE Conditional Branching

**Estimated effort:** 1–2 weeks

### New `src/app/(mainPages)/recipe/component/BranchNode.tsx`
- Modeled on `forloop/ForLoopStartNode.tsx` (proven multi-port node pattern)
- Two output `<Handle>` elements: `true` (green, position Right-top) and `false` (red, position Right-bottom)
- Displays condition summary inline (e.g. "label == invoice")
- Clicking opens a side panel that embeds existing `customnode/ConditionSection.tsx` for condition editing
- Node color: indigo/purple to distinguish from agent nodes (blue)

**Node data shape:**
```typescript
interface BranchNodeData {
  step: number;
  label: string;
  condition: {
    source_step: number;
    field: string;
    operator: '>' | '<' | '>=' | '<=' | '==' | '!=';
    value: string;
  };
  true_target: string;   // node id
  false_target: string;  // node id
}
```

### `floweditor/FlowEditor.tsx`
- Import and register `BranchNode` in the `nodeTypes` map

### Toolbar / node palette
- Add "Add Branch" button that inserts a `branch` node at the canvas center

### Edge handling
- True-port edges render in green; false-port edges render in red/orange
- Skipped-branch edges/nodes render with reduced opacity after execution

---

## Feature 3: HITL Approval Nodes

**Estimated effort:** 1–2 weeks

### New `src/app/(mainPages)/recipe/component/ApprovalNode.tsx`
- Amber/yellow background with a pause (`⏸`) icon
- Displays: `assigned_to` user, truncated `message_template`, list of action button labels
- Clicking opens a side panel with full configuration:
  - Assigned-to user selector
  - Message template textarea (supports `{{#N}}` references)
  - Action buttons list (add/remove rows, each with label + target node selector)
  - Timeout hours input
  - Delivery dropdown: email / in-app / slack

**Node data shape:**
```typescript
interface ApprovalNodeData {
  step: number;
  assigned_to: string;
  message_template: string;
  action_buttons: { label: string; next_node_id: string }[];
  timeout_hours: number;
  delivery: 'email' | 'in-app' | 'slack';
}
```

### `floweditor/FlowEditor.tsx`
- Import and register `ApprovalNode` in the `nodeTypes` map

### New approvals page: `src/app/(mainPages)/recipe/approvals/page.tsx`
- Fetches `GET /api/recipes/approvals/?status=pending`
- Renders a list/table of pending approvals: recipe name, step, assigned-to, created-at, message preview
- Each row opens an **Approval Detail Dialog**:
  - Shows execution context (prior step outputs via `stepwise_op`)
  - Renders action buttons (from `action_buttons` config)
  - Comment textarea
  - On button click: `POST /api/recipes/approvals/<id>/respond` with `{action, comment}`
  - Toast notification on success/error

### New `src/app/services/approvals.ts`
```typescript
export const fetchPendingApprovals = () => fetch(`${BASE_URL}/recipes/approvals/?status=pending`, ...)
export const respondToApproval = (id: number, action: string, comment: string) =>
  fetch(`${BASE_URL}/recipes/approvals/${id}/respond`, { method: 'POST', ... })
```

### Notification badge
- Wire existing notifications UI to include pending approval count from `/api/recipes/approvals/?status=pending`

---

## Feature 4: Knowledge Base

**Estimated effort:** 2–3 weeks

### `src/app/(mainPages)/knowledge-base/page.tsx` — currently empty, fill with:

**KB list view:**
- Card grid showing: name, document count, last updated, status badge
- "Create Knowledge Base" button → dialog with name + description fields
- Calls `POST /api/knowledge-base/`

**KB detail view** (`/knowledge-base/[id]/page.tsx`):
- Document table: filename, chunk count, SHA-1 dedup status, index status badge (pending / indexed / failed), indexed-at timestamp
- "Upload Document" button → file picker → `POST /api/knowledge-base/<id>/upload`
- Delete KB button

### New `src/app/services/knowledgeBase.ts`
```typescript
export const fetchKnowledgeBases = () => fetch(`${BASE_URL}/knowledge-base/`, ...)
export const createKnowledgeBase = (payload: { name: string; description: string }) =>
  fetch(`${BASE_URL}/knowledge-base/`, { method: 'POST', ... })
export const uploadDocument = (kbId: number, file: File) => {
  const form = new FormData(); form.append('file', file);
  return fetch(`${BASE_URL}/knowledge-base/${kbId}/upload`, { method: 'POST', body: form, ... });
}
export const fetchDocuments = (kbId: number) =>
  fetch(`${BASE_URL}/knowledge-base/${kbId}/documents/`, ...)
export const deleteKnowledgeBase = (kbId: number) =>
  fetch(`${BASE_URL}/knowledge-base/${kbId}/`, { method: 'DELETE', ... })
```

### Agent builder — `src/app/(mainPages)/agentbuilder/`
- Add a "Knowledge Base" dropdown in the agent configuration panel
- Fetches `/api/knowledge-base/` for options
- Selected KB ID is saved in agent config (`knowledge_base_id`)

### Recipe flow editor — custom agent node config panel
- Show KB selector in the node configuration side panel (for custom agent nodes)

---

## Reusable Existing Components

| Need | Existing component |
|------|--------------------|
| Condition builder UI | `customnode/ConditionSection.tsx` |
| Multi-port node pattern | `forloop/ForLoopStartNode.tsx` |
| Side panel / drawer | `<Sheet>` from `src/components/ui/sheet.tsx` |
| Status badges | `<Badge>` from `src/components/ui/badge.tsx` |
| Toast notifications | `useToast()` from `src/hooks/use-toast.ts` |
| Dialog | `<Dialog>` from `src/components/ui/dialog.tsx` |
| File upload pattern | `user_files` service in existing `src/app/services/userFiles.ts` |
| Auth token in requests | `cookieUtils.get('access-token')` from `src/lib/cookieUtils.ts` |
| Base URL | `BASE_URL` from `src/app/services/config.tsx` |

---

## Verification

| Feature | How to verify |
|---------|---------------|
| Streaming | Open agent chat, send a prompt, observe tokens appearing progressively without waiting for full response |
| IF/ELSE | Add branch node to a recipe; connect two different agent nodes to true/false ports; run recipe; confirm correct branch executes and the other is visually marked as skipped |
| HITL | Run recipe with approval node; confirm execution pauses; pending approval appears in approvals page; click Approve/Reject; confirm recipe resumes correct branch |
| Knowledge Base | Create KB, upload PDF, wait for "indexed" status, attach KB to agent in agent builder, execute agent with a question about the PDF, confirm answer references KB content |
