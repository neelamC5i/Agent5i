"use client";

import { useEffect, useMemo, useState } from 'react';
import {
  Area,
  AreaChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';

import { Button } from '@/planner/shared/components/ui/Button';
import { apiFetch } from '@/planner/api/apiClient';
import { cookieUtils } from '@/lib/cookieUtils';

const getAccessToken = () =>
  (typeof window !== 'undefined' && cookieUtils.get('access-token')) || '';

interface KpiPoint {
  timestamp: string;
  throughput_per_hour: number;
  avg_tat_minutes: number;
  sla_breach_rate: number;
  backlog: number;
}

interface KpiSummaryResponse {
  tenant_id: string | null;
  scope: any;
  metrics: {
    throughput_per_hour: number;
    avg_tat_minutes: number;
    sla_breach_rate: number;
    backlog: number;
  };
}

export default function RealtimeKpiDashboard() {
  const accessToken = getAccessToken();

  const [points, setPoints] = useState<KpiPoint[]>([]);
  const [scope, setScope] = useState<any | null>(null);
  const [initialMetrics, setInitialMetrics] = useState<KpiSummaryResponse['metrics'] | null>(
    null,
  );
  const [connected, setConnected] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!accessToken) return;

    let closed = false;

    async function loadSummary() {
      try {
        const data = await apiFetch<KpiSummaryResponse>('/kpis/summary', {}, accessToken);
        if (closed) return;
        setScope(data.scope);
        setInitialMetrics(data.metrics);
      } catch (err: any) {
        if (closed) return;
        setError(err?.details?.detail || 'Unable to load KPI summary');
      }
    }

    loadSummary();

    return () => {
      closed = true;
    };
  }, [accessToken]);

  useEffect(() => {
    if (!accessToken) return;

    let ws: WebSocket | null = null;
    let cancelled = false;

    const wsOrigin = typeof window !== 'undefined'
      ? window.location.origin.replace(/^http/, 'ws')
      : '';
    const wsUrl = `${wsOrigin}/api/planner/kpis/ws?token=${accessToken}`;

    try {
      ws = new WebSocket(wsUrl);
    } catch (err) {
      setError('Unable to connect to KPI WebSocket');
      return;
    }

    ws.onopen = () => {
      if (cancelled) return;
      setConnected(true);
      setError(null);
    };

    ws.onmessage = (event) => {
      if (cancelled) return;
      try {
        const payload = JSON.parse(event.data);
        if (payload.type === 'init') {
          setScope((prev: any) => prev ?? payload.scope);
          return;
        }
        if (payload.type === 'point') {
          const p: KpiPoint = {
            timestamp: payload.timestamp,
            throughput_per_hour: payload.metrics.throughput_per_hour,
            avg_tat_minutes: payload.metrics.avg_tat_minutes,
            sla_breach_rate: payload.metrics.sla_breach_rate,
            backlog: payload.metrics.backlog,
          };
          setPoints((prev) => {
            const next = [...prev, p];
            return next.slice(-60);
          });
        }
      } catch {
        // ignore malformed messages
      }
    };

    ws.onerror = () => {
      if (cancelled) return;
      setError('KPI stream error');
      setConnected(false);
    };

    ws.onclose = () => {
      if (cancelled) return;
      setConnected(false);
    };

    return () => {
      cancelled = true;
      if (ws && ws.readyState === WebSocket.OPEN) {
        ws.close();
      }
    };
  }, [accessToken]);

  const chartData = useMemo(
    () =>
      points.map((p) => ({
        time: new Date(p.timestamp).toLocaleTimeString(),
        ...p,
      })),
    [points],
  );

  if (!accessToken) {
    return (
      <div className="h-[calc(100vh-56px)] flex items-center justify-center bg-gray-50">
        <p className="text-sm text-gray-500">Sign in to view live KPIs.</p>
      </div>
    );
  }

  return (
    <div className="min-h-[calc(100vh-56px)] bg-gray-50">
      <div className="p-8 flex flex-col gap-6">
      <header className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-950">Real-time KPI Dashboard</h1>
          <p className="text-sm text-gray-500 mt-1">
            Live process metrics scoped by your RBAC permissions.
          </p>
        </div>
        <div className="flex items-center gap-3 text-xs text-gray-500">
          <span
            className={
              connected
                ? 'inline-flex items-center rounded-full bg-emerald-50 px-2 py-1 text-emerald-700 border border-emerald-200'
                : 'inline-flex items-center rounded-full bg-rose-50 px-2 py-1 text-rose-700 border border-rose-200'
            }
          >
            <span className="h-2 w-2 rounded-full bg-current mr-1" />
            {connected ? 'Live' : 'Disconnected'}
          </span>
        </div>
      </header>

      {scope && (
        <div className="rounded-lg border border-primary-500/20 bg-primary-50 px-4 py-3 text-xs text-primary-900 flex items-center justify-between">
          <div>
            <div className="font-semibold mb-1">Active RBAC scope</div>
            <div className="flex flex-wrap gap-3">
              <span>
                Brands:
                <span className="ml-1 font-mono">{(scope.brands || []).join(', ') || 'All'}</span>
              </span>
              <span>
                Countries:
                <span className="ml-1 font-mono">{(scope.countries || []).join(', ') || 'All'}</span>
              </span>
              <span>
                Departments:
                <span className="ml-1 font-mono">{(scope.departments || []).join(', ') || 'All'}</span>
              </span>
            </div>
          </div>
          <Button variant="ghost" size="sm">
            View filters
          </Button>
        </div>
      )}

      {error && (
        <div className="rounded-md border border-error-500/30 bg-error-500/5 px-3 py-2 text-xs text-error-600">
          {error}
        </div>
      )}

      <main className="grid grid-cols-3 gap-6 flex-1 min-h-0">
        <section className="col-span-2 rounded-xl border border-gray-200 bg-white p-4 flex flex-col min-h-0">
          <div className="flex items-center justify-between mb-3">
            <div>
              <h2 className="text-sm font-semibold text-gray-900">Throughput & backlog</h2>
              <p className="text-xs text-gray-500">Events per hour vs. backlog size over time.</p>
            </div>
          </div>
          <div className="flex-1 min-h-0">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={chartData} margin={{ left: 0, right: 16, top: 8 }}>
                <defs>
                  <linearGradient id="colorThroughput" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#6366F1" stopOpacity={0.4} />
                    <stop offset="95%" stopColor="#6366F1" stopOpacity={0} />
                  </linearGradient>
                  <linearGradient id="colorBacklog" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#F97316" stopOpacity={0.4} />
                    <stop offset="95%" stopColor="#F97316" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#E5E7EB" />
                <XAxis dataKey="time" tick={{ fontSize: 10 }} />
                <YAxis
                  yAxisId="left"
                  tick={{ fontSize: 10 }}
                  tickLine={false}
                  axisLine={false}
                  stroke="#6366F1"
                />
                <YAxis
                  yAxisId="right"
                  orientation="right"
                  tick={{ fontSize: 10 }}
                  tickLine={false}
                  axisLine={false}
                  stroke="#F97316"
                />
                <Tooltip contentStyle={{ fontSize: 11 }} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Area
                  yAxisId="left"
                  type="monotone"
                  dataKey="throughput_per_hour"
                  name="Throughput / hr"
                  stroke="#6366F1"
                  fillOpacity={1}
                  fill="url(#colorThroughput)"
                />
                <Area
                  yAxisId="right"
                  type="monotone"
                  dataKey="backlog"
                  name="Backlog"
                  stroke="#F97316"
                  fillOpacity={1}
                  fill="url(#colorBacklog)"
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </section>

        <section className="rounded-xl border border-gray-200 bg-white p-4 flex flex-col gap-4">
          <div>
            <h2 className="text-sm font-semibold text-gray-900 mb-1">Latency & SLA</h2>
            <p className="text-xs text-gray-500 mb-3">
              Average turnaround time and SLA breach rate over time.
            </p>
            <div className="h-48">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={chartData} margin={{ left: 0, right: 8, top: 8 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E5E7EB" />
                  <XAxis dataKey="time" tick={{ fontSize: 10 }} />
                  <YAxis
                    yAxisId="left"
                    tick={{ fontSize: 10 }}
                    tickLine={false}
                    axisLine={false}
                    stroke="#0EA5E9"
                  />
                  <YAxis
                    yAxisId="right"
                    orientation="right"
                    tickFormatter={(v) => `${(v * 100).toFixed(1)}%`}
                    tick={{ fontSize: 10 }}
                    tickLine={false}
                    axisLine={false}
                    stroke="#EF4444"
                  />
                  <Tooltip
                    contentStyle={{ fontSize: 11 }}
                    formatter={(value: any, name: string) => {
                      if (name === 'SLA breach rate') {
                        return [`${(value * 100).toFixed(2)}%`, name];
                      }
                      return [value, name];
                    }}
                  />
                  <Legend wrapperStyle={{ fontSize: 11 }} />
                  <Line
                    yAxisId="left"
                    type="monotone"
                    dataKey="avg_tat_minutes"
                    name="Avg TAT (min)"
                    stroke="#0EA5E9"
                    dot={false}
                  />
                  <Line
                    yAxisId="right"
                    type="monotone"
                    dataKey="sla_breach_rate"
                    name="SLA breach rate"
                    stroke="#EF4444"
                    dot={false}
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>

          {initialMetrics && (
            <div className="mt-auto rounded-lg border border-gray-100 bg-gray-50 p-3 text-xs text-gray-700">
              <div className="font-semibold mb-2">Current snapshot</div>
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <div className="text-[11px] text-gray-500">Throughput / hr</div>
                  <div className="font-mono text-sm">{initialMetrics.throughput_per_hour}</div>
                </div>
                <div>
                  <div className="text-[11px] text-gray-500">Backlog</div>
                  <div className="font-mono text-sm">{initialMetrics.backlog}</div>
                </div>
                <div>
                  <div className="text-[11px] text-gray-500">Avg TAT (min)</div>
                  <div className="font-mono text-sm">{initialMetrics.avg_tat_minutes}</div>
                </div>
                <div>
                  <div className="text-[11px] text-gray-500">SLA breach rate</div>
                  <div className="font-mono text-sm">
                    {(initialMetrics.sla_breach_rate * 100).toFixed(1)}%
                  </div>
                </div>
              </div>
            </div>
          )}
        </section>
      </main>
      </div>
    </div>
  );
}
