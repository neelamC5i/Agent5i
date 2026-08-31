"use client";

import React, { useState } from 'react';
import { AlertCircle, CheckCircle, Loader2, X } from 'lucide-react';
import type {
  OrchestratorExportPreview,
  CatalogOverride,
} from '@/planner/features/process-map/api/orchestratorExportClient';
import type { ExportStatus } from '@/planner/features/process-map/hooks/useExportToOrchestrator';

const CATALOG_KINDS: Array<{ value: string; label: string }> = [
  { value: 'agent', label: 'Built-in Agent' },
  { value: 'custom-agent', label: 'Custom Agent' },
  { value: 'custom-supervisor', label: 'Custom Supervisor Agent' },
  { value: 'custom-sequential', label: 'Custom Sequential Agent' },
  { value: 'toolkit_tool', label: 'Toolkit Tool' },
  { value: 'agent_tool', label: 'Agent Tool' },
  { value: 'mcp_tool', label: 'MCP Tool' },
];

interface OrchestratorExportModalProps {
  status: ExportStatus;
  preview: OrchestratorExportPreview | null;
  error: string | null;
  defaultName: string;
  resolutions: Record<string, CatalogOverride>;
  onResolveNode: (nodeId: string, override: CatalogOverride | null) => void;
  onConfirm: (name: string, description?: string, folder?: string) => void;
  onRetryPreview: () => void;
  onClose: () => void;
  onGoToOrchestrator: () => void;
}

function UnmatchedNodeRow({
  nodeId,
  nodeName,
  blocking,
  resolution,
  linkRejected,
  onResolveNode,
}: {
  nodeId: string;
  nodeName: string;
  blocking: boolean;
  resolution: CatalogOverride | undefined;
  linkRejected: boolean;
  onResolveNode: (nodeId: string, override: CatalogOverride | null) => void;
}) {
  const [kind, setKind] = useState(resolution?.kind || CATALOG_KINDS[0].value);
  const [name, setName] = useState(resolution?.name || '');

  return (
    <div className="p-3 border border-gray-200 rounded-lg space-y-2">
      <div className="flex items-center gap-2">
        <AlertCircle size={14} className={blocking ? 'text-amber-500' : 'text-gray-400'} />
        <span className="text-sm font-medium text-gray-800">{nodeName}</span>
        {!blocking && <span className="text-xs text-gray-400">(manual step)</span>}
        {resolution && !linkRejected && <CheckCircle size={14} className="text-green-600 ml-auto" />}
      </div>
      <p className="text-xs text-gray-500">
        No matching agent/tool found. This step will be created as a placeholder you can
        configure later on the Orchestrator canvas — or link it now if you know the exact name.
      </p>
      {linkRejected && (
        <p className="text-xs text-red-600">
          &quot;{resolution?.name}&quot; was not found in the catalog. Check the name and try again.
        </p>
      )}
      <div className="flex items-center gap-2">
        <select
          value={kind}
          onChange={(e) => setKind(e.target.value)}
          className="text-xs border border-gray-300 rounded px-2 py-1 flex-shrink-0"
        >
          {CATALOG_KINDS.map((k) => (
            <option key={k.value} value={k.value}>{k.label}</option>
          ))}
        </select>
        <input
          type="text"
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="Exact name in the platform"
          className={`text-xs border rounded px-2 py-1 flex-1 ${linkRejected ? 'border-red-400' : 'border-gray-300'}`}
        />
        <button
          type="button"
          onClick={() => onResolveNode(nodeId, name.trim() ? { kind, name: name.trim() } : null)}
          className="text-xs px-2 py-1 bg-purple-600 text-white rounded hover:bg-purple-700 disabled:opacity-40"
          disabled={!name.trim()}
        >
          Link
        </button>
        {resolution && (
          <button
            type="button"
            onClick={() => { setName(''); onResolveNode(nodeId, null); }}
            className="text-xs px-2 py-1 border border-gray-300 rounded hover:bg-gray-50"
          >
            Clear
          </button>
        )}
      </div>
    </div>
  );
}

export function OrchestratorExportModal({
  status,
  preview,
  error,
  defaultName,
  resolutions,
  onResolveNode,
  onConfirm,
  onRetryPreview,
  onClose,
  onGoToOrchestrator,
}: OrchestratorExportModalProps) {
  const [name, setName] = useState(defaultName);
  const [folder, setFolder] = useState('');

  return (
    <div className="fixed inset-0 z-[9999] bg-black/40 flex items-center justify-center p-4">
      <div className="bg-white rounded-lg shadow-xl w-full max-w-lg max-h-[85vh] overflow-hidden flex flex-col">
        <div className="px-5 py-3 bg-gray-50 border-b border-gray-200 flex items-center justify-between flex-shrink-0">
          <h3 className="font-semibold text-gray-800">Export to Orchestrator</h3>
          <button onClick={onClose} className="p-1 hover:bg-gray-200 rounded">
            <X size={16} />
          </button>
        </div>

        <div className="p-5 overflow-y-auto flex-1 space-y-4">
          {status === 'previewing' && (
            <div className="flex items-center gap-2 text-gray-500 py-8 justify-center">
              <Loader2 size={18} className="animate-spin" />
              <span className="text-sm">Checking the process...</span>
            </div>
          )}

          {status === 'error' && preview && preview.validation.errors.length > 0 && (
            <div>
              <h4 className="text-sm font-semibold text-red-700 mb-2">
                This process can&apos;t be exported yet
              </h4>
              <div className="space-y-2">
                {preview.validation.errors.map((issue, idx) => (
                  <div key={idx} className="p-2 rounded text-sm bg-red-50 text-red-700 border border-red-200">
                    {issue.message}
                  </div>
                ))}
              </div>
              <button
                onClick={onRetryPreview}
                className="mt-3 text-sm text-purple-700 hover:underline"
              >
                Re-check
              </button>
            </div>
          )}

          {status === 'error' && !preview && error && (
            <div className="p-3 rounded text-sm bg-red-50 text-red-700 border border-red-200">
              {error}
            </div>
          )}

          {(status === 'needs-resolution' || status === 'confirming') && preview && (
            <>
              {(preview.decision_nodes_mapped.length > 0 || preview.loop_nodes_mapped.length > 0) && (
                <div className="p-3 rounded-lg bg-amber-50 border border-amber-200 space-y-2">
                  {preview.decision_nodes_mapped.length > 0 && (
                    <div>
                      <p className="text-sm font-medium text-amber-800">
                        {preview.decision_nodes_mapped.length} decision point(s) need manual review
                      </p>
                      <p className="text-xs text-amber-700">
                        The Orchestrator can&apos;t automatically pick a branch. Each decision point
                        will pause the run for manual approval — resume only the branch that should
                        proceed and leave the others un-resumed.
                      </p>
                    </div>
                  )}
                  {preview.loop_nodes_mapped.length > 0 && (
                    <div>
                      <p className="text-sm font-medium text-amber-800">
                        {preview.loop_nodes_mapped.length} loop(s) will pause for manual decision
                      </p>
                      <p className="text-xs text-amber-700">
                        Each loop back-edge is replaced with a pause point. When running this
                        workflow, resume to repeat the loop or proceed to skip it.
                      </p>
                    </div>
                  )}
                </div>
              )}

              <div>
                <label className="text-sm font-medium text-gray-700 block mb-1">
                  Orchestrator name
                </label>
                <input
                  type="text"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  className="w-full text-sm border border-gray-300 rounded px-3 py-2"
                />
              </div>
              <div>
                <label className="text-sm font-medium text-gray-700 block mb-1">
                  Folder <span className="text-gray-400 font-normal">(optional)</span>
                </label>
                <input
                  type="text"
                  value={folder}
                  onChange={(e) => setFolder(e.target.value)}
                  placeholder="Folder name (leave blank for no folder)"
                  className="w-full text-sm border border-gray-300 rounded px-3 py-2"
                />
              </div>

              {error && (
                <div className="p-3 rounded-lg bg-red-50 border border-red-200">
                  <p className="text-sm text-red-700">{error}</p>
                </div>
              )}

              {preview.catalog_diff.unmatched.length > 0 && (
                <div className="space-y-2">
                  <h4 className="text-sm font-semibold text-gray-800">
                    {preview.catalog_diff.unmatched.length} step(s) have no matching agent/tool
                  </h4>
                  {preview.catalog_diff.unmatched.map((u) => (
                    <UnmatchedNodeRow
                      key={u.node_id}
                      nodeId={u.node_id}
                      nodeName={u.node_name}
                      blocking={u.blocking}
                      resolution={resolutions[u.node_id]}
                      linkRejected={!!resolutions[u.node_id]}
                      onResolveNode={onResolveNode}
                    />
                  ))}
                </div>
              )}
            </>
          )}

          {status === 'done' && (
            <div className="flex items-center gap-2 text-green-700 py-4">
              <CheckCircle size={20} />
              <span className="text-sm font-medium">Orchestrator created successfully.</span>
            </div>
          )}
        </div>

        {(status === 'needs-resolution' || status === 'confirming') && (
          <div className="px-5 py-3 border-t border-gray-200 flex justify-end gap-2 flex-shrink-0">
            <button
              onClick={onClose}
              className="px-4 py-2 text-sm border border-gray-300 rounded-md hover:bg-gray-50"
            >
              Cancel
            </button>
            <button
              onClick={() => onConfirm(name, undefined, folder.trim() || undefined)}
              disabled={!name.trim() || status === 'confirming'}
              className="px-4 py-2 text-sm bg-purple-600 text-white rounded-md hover:bg-purple-700 disabled:opacity-50 flex items-center gap-2"
            >
              {status === 'confirming' && <Loader2 size={14} className="animate-spin" />}
              Confirm &amp; Create Orchestrator
            </button>
          </div>
        )}

        {status === 'done' && (
          <div className="px-5 py-3 border-t border-gray-200 flex justify-end gap-2 flex-shrink-0">
            <button
              onClick={onClose}
              className="px-4 py-2 text-sm border border-gray-300 rounded-md hover:bg-gray-50"
            >
              Close
            </button>
            <button
              onClick={onGoToOrchestrator}
              className="px-4 py-2 text-sm bg-purple-600 text-white rounded-md hover:bg-purple-700"
            >
              Open in Orchestrator
            </button>
          </div>
        )}
      </div>
    </div>
  );
}

export default OrchestratorExportModal;
