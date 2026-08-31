"use client";

import { useState, useEffect } from 'react';

import { apiFetch } from '@/planner/api/apiClient';
import type { AuditLogEntry, AuditLogListResponse } from '../types';

interface AuditLogsTabProps {
  accessToken: string;
}

export default function AuditLogsTab({ accessToken }: AuditLogsTabProps) {
  const [logs, setLogs] = useState<AuditLogEntry[]>([]);
  const [logSearch, setLogSearch] = useState('');

  useEffect(() => {
    async function loadLogs() {
      const params = new URLSearchParams();
      if (logSearch) params.set('search', logSearch);
      const res = await apiFetch<AuditLogListResponse>(`/tenant-admin/audit-logs?${params.toString()}`, {}, accessToken);
      setLogs(res.data);
    }
    loadLogs().catch(console.error);
  }, [accessToken, logSearch]);

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between gap-4">
        <input type="search" value={logSearch} onChange={(e) => setLogSearch(e.target.value)} placeholder="Search by actor, action or target..." className="w-80 rounded-md border border-gray-200 px-3 py-2 text-xs focus:outline-none focus:ring-2 focus:ring-primary-500" />
      </div>

      <div className="overflow-hidden rounded-xl border border-gray-200 bg-white">
        <table className="min-w-full text-left text-xs">
          <thead className="bg-gray-50 text-[11px] uppercase tracking-wide text-gray-500">
            <tr>
              <th className="px-4 py-2 font-medium">Time</th>
              <th className="px-4 py-2 font-medium">Actor</th>
              <th className="px-4 py-2 font-medium">Action</th>
              <th className="px-4 py-2 font-medium">Target</th>
            </tr>
          </thead>
          <tbody>
            {logs.map((log) => (
              <tr key={log.id} className="border-t border-gray-100">
                <td className="px-4 py-2 text-gray-700">{new Date(log.timestamp).toLocaleString()}</td>
                <td className="px-4 py-2 text-gray-900">{log.actor}</td>
                <td className="px-4 py-2 text-gray-700">{log.action}</td>
                <td className="px-4 py-2 text-gray-700">{log.target || '\u2014'}</td>
              </tr>
            ))}
            {logs.length === 0 && (
              <tr><td colSpan={4} className="px-4 py-6 text-center text-xs text-gray-500">No audit events recorded yet.</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
