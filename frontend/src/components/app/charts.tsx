"use client";

import { useSyncExternalStore, type ReactNode } from "react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import type { DashboardCharts } from "@/lib/types";
import { compactCurrency } from "@/lib/utils";

const COLORS = ["#4f46e5", "#10b981", "#f59e0b", "#0ea5e9", "#ef4444", "#8b5cf6"];

const subscribeNoop = () => () => {};

function ChartFrame({ height = 240, children }: { height?: number; children: ReactNode }) {
  const mounted = useSyncExternalStore(
    subscribeNoop,
    () => true,
    () => false,
  );
  return (
    <div style={{ height }} className="w-full">
      {mounted ? children : <div className="h-full w-full animate-pulse rounded-xl bg-slate-100" />}
    </div>
  );
}

const tooltipStyle = {
  borderRadius: 12,
  border: "1px solid #e2e8f0",
  boxShadow: "0 10px 30px rgba(15,23,42,0.08)",
  fontSize: 12,
};

function money(value: number | string) {
  return compactCurrency(Number(value));
}

export function CollectionTrend({
  data,
  height,
}: {
  data: DashboardCharts["fee_collection_trend"];
  height?: number;
}) {
  return (
    <ChartFrame height={height}>
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={data} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
          <defs>
            <linearGradient id="collectionFill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#4f46e5" stopOpacity={0.35} />
              <stop offset="100%" stopColor="#4f46e5" stopOpacity={0.02} />
            </linearGradient>
          </defs>
          <CartesianGrid strokeDasharray="3 3" stroke="#eef2f7" vertical={false} />
          <XAxis dataKey="label" tick={{ fontSize: 11, fill: "#94a3b8" }} tickLine={false} axisLine={false} />
          <YAxis tickFormatter={money} tick={{ fontSize: 11, fill: "#94a3b8" }} tickLine={false} axisLine={false} width={58} />
          <Tooltip contentStyle={tooltipStyle} formatter={(value) => money(value as number)} />
          <Area type="monotone" dataKey="value" name="Collected" stroke="#4f46e5" strokeWidth={2.5} fill="url(#collectionFill)" />
        </AreaChart>
      </ResponsiveContainer>
    </ChartFrame>
  );
}

export function IncomeVsExpense({
  data,
  height,
}: {
  data: DashboardCharts["income_vs_expenses"];
  height?: number;
}) {
  return (
    <ChartFrame height={height}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#eef2f7" vertical={false} />
          <XAxis dataKey="label" tick={{ fontSize: 11, fill: "#94a3b8" }} tickLine={false} axisLine={false} />
          <YAxis tickFormatter={money} tick={{ fontSize: 11, fill: "#94a3b8" }} tickLine={false} axisLine={false} width={58} />
          <Tooltip contentStyle={tooltipStyle} formatter={(value) => money(value as number)} />
          <Legend iconType="circle" wrapperStyle={{ fontSize: 12 }} />
          <Bar dataKey="income" name="Income" fill="#4f46e5" radius={[6, 6, 0, 0]} maxBarSize={26} />
          <Bar dataKey="expense" name="Expense" fill="#f59e0b" radius={[6, 6, 0, 0]} maxBarSize={26} />
        </BarChart>
      </ResponsiveContainer>
    </ChartFrame>
  );
}

export function PaymentMethodDonut({
  data,
  height,
}: {
  data: DashboardCharts["payment_method_distribution"];
  height?: number;
}) {
  if (data.length === 0) {
    return (
      <div className="flex h-[240px] items-center justify-center text-sm text-slate-400">
        No payments recorded yet
      </div>
    );
  }
  return (
    <ChartFrame height={height}>
      <ResponsiveContainer width="100%" height="100%">
        <PieChart>
          <Pie data={data} dataKey="value" nameKey="label" innerRadius={55} outerRadius={85} paddingAngle={3}>
            {data.map((entry, index) => (
              <Cell key={entry.label} fill={COLORS[index % COLORS.length]} />
            ))}
          </Pie>
          <Tooltip contentStyle={tooltipStyle} formatter={(value) => money(value as number)} />
          <Legend iconType="circle" wrapperStyle={{ fontSize: 12 }} />
        </PieChart>
      </ResponsiveContainer>
    </ChartFrame>
  );
}

export function BranchCollection({
  data,
  height,
}: {
  data: DashboardCharts["branch_performance"];
  height?: number;
}) {
  const rows = data.map((row) => ({
    branch: row.branch,
    Expected: Number(row.expected),
    Collected: Number(row.collected),
  }));
  return (
    <ChartFrame height={height}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={rows} layout="vertical" margin={{ top: 8, right: 12, left: 8, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#eef2f7" horizontal={false} />
          <XAxis type="number" tickFormatter={money} tick={{ fontSize: 11, fill: "#94a3b8" }} tickLine={false} axisLine={false} />
          <YAxis dataKey="branch" type="category" tick={{ fontSize: 11, fill: "#64748b" }} tickLine={false} axisLine={false} width={90} />
          <Tooltip contentStyle={tooltipStyle} formatter={(value) => money(value as number)} />
          <Legend iconType="circle" wrapperStyle={{ fontSize: 12 }} />
          <Bar dataKey="Expected" fill="#c7d2fe" radius={[0, 6, 6, 0]} maxBarSize={14} />
          <Bar dataKey="Collected" fill="#4f46e5" radius={[0, 6, 6, 0]} maxBarSize={14} />
        </BarChart>
      </ResponsiveContainer>
    </ChartFrame>
  );
}
