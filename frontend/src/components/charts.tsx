"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { EmptyState } from "@/components/ui";

const STATUS_COLORS: Record<string, string> = {
  "On Track": "#10b981",
  Completed: "#6366f1",
  Delayed: "#f59e0b",
  "At Risk": "#f43f5e",
  "Not Started": "#a3a3a3",
};

export function PlannedVsCompletedChart({
  data,
}: {
  data: { name: string; planned: number; completed: number }[];
}) {
  return (
    <ResponsiveContainer width="100%" height={260}>
      <BarChart data={data} margin={{ top: 4, right: 8, left: -18, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="#eeeeea" vertical={false} />
        <XAxis
          dataKey="name"
          tick={{ fontSize: 11, fill: "#737373" }}
          tickLine={false}
          axisLine={{ stroke: "#e7e6e1" }}
        />
        <YAxis tick={{ fontSize: 11, fill: "#737373" }} tickLine={false} axisLine={false} allowDecimals={false} />
        <Tooltip
          cursor={{ fill: "rgba(99,102,241,0.06)" }}
          contentStyle={{ borderRadius: 12, border: "1px solid #e7e6e1", fontSize: 12 }}
        />
        <Legend wrapperStyle={{ fontSize: 12 }} />
        <Bar dataKey="planned" name="Planned" fill="#a5b4fc" radius={[4, 4, 0, 0]} />
        <Bar dataKey="completed" name="Completed" fill="#6366f1" radius={[4, 4, 0, 0]} />
      </BarChart>
    </ResponsiveContainer>
  );
}

export function StatusDonut({ data }: { data: { status: string; count: number }[] }) {
  return (
    <ResponsiveContainer width="100%" height={260}>
      <PieChart>
        <Pie
          data={data}
          dataKey="count"
          nameKey="status"
          innerRadius={62}
          outerRadius={92}
          paddingAngle={3}
          strokeWidth={0}
        >
          {data.map((d) => (
            <Cell key={d.status} fill={STATUS_COLORS[d.status] ?? "#a3a3a3"} />
          ))}
        </Pie>
        <Tooltip contentStyle={{ borderRadius: 12, border: "1px solid #e7e6e1", fontSize: 12 }} />
        <Legend wrapperStyle={{ fontSize: 12 }} />
      </PieChart>
    </ResponsiveContainer>
  );
}

export function ScoreTrendChart({
  data,
}: {
  data: { month: string; avg: number | null }[];
}) {
  const nonNullCount = data.filter((d) => d.avg != null).length;
  if (nonNullCount < 2) {
    return <EmptyState title="Trend builds as monthly reviews are saved" />;
  }
  return (
    <ResponsiveContainer width="100%" height={260}>
      <LineChart data={data} margin={{ top: 8, right: 8, left: -22, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="#eeeeea" vertical={false} />
        <XAxis dataKey="month" tick={{ fontSize: 11, fill: "#737373" }} tickLine={false} axisLine={{ stroke: "#e7e6e1" }} />
        <YAxis domain={[0, 5]} tick={{ fontSize: 11, fill: "#737373" }} tickLine={false} axisLine={false} />
        <Tooltip contentStyle={{ borderRadius: 12, border: "1px solid #e7e6e1", fontSize: 12 }} />
        <Line
          type="monotone"
          dataKey="avg"
          name="Avg score"
          stroke="#6366f1"
          strokeWidth={2.5}
          dot={{ r: 3.5, fill: "#6366f1" }}
          connectNulls
        />
      </LineChart>
    </ResponsiveContainer>
  );
}
