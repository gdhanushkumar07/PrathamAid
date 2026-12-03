import { createFileRoute, Link, useRouteContext } from "@tanstack/react-router";
import { useQuery } from "@tanstack/react-query";
import PageContainer from "@/components/layout/page-container";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardAction,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Icons } from "@/components/icons";
import { prathamApi } from "@/api/prathamaid";
import { TriageBadge } from "@/components/clinical/triage-badge";
import { siteConfig } from "@/config/site";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

export const Route = createFileRoute("/dashboard/overview")({
  head: () => ({
    meta: [{ title: "PrathamAid · OPD Overview" }],
  }),
  component: OverviewPage,
});

function OverviewPage() {
  const { user } = useRouteContext({ from: "/dashboard" });
  const isAllowed = user.role === "admin" || user.role === "supervisor";

  const { data: metrics, isLoading: metricsLoading } = useQuery({
    queryKey: ["prathamaid", "metrics"],
    queryFn: prathamApi.getMetrics,
    refetchInterval: 10000,
    enabled: isAllowed,
  });

  const { data: queue } = useQuery({
    queryKey: ["prathamaid", "queue"],
    queryFn: () => prathamApi.getQueue(false),
    refetchInterval: 5000,
    enabled: isAllowed,
  });

  const op = metrics?.operational;

  return (
    <PageContainer
      access={isAllowed}
      pageTitle="OPD Triage Command Center"
      pageDescription={`${siteConfig.hospitalName} · ${siteConfig.shiftName}`}
      pageHeaderAction={
        <div className="flex gap-2">
          <Button render={<Link to="/dashboard/triage" />} size="sm">
            <Icons.firstAid className="mr-1.5 size-4" />
            New Nurse Triage
          </Button>
          <Button
            render={<Link to="/dashboard/queue" />}
            variant="outline"
            size="sm"
          >
            <Icons.stethoscope className="mr-1.5 size-4" />
            Doctor Queue
          </Button>
        </div>
      }
    >
      <div className="flex flex-col gap-5">
        {/* Top KPI Strip */}
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-4">
          <Card>
            <CardHeader>
              <CardDescription>Patients Assessed (Shift)</CardDescription>
              <CardTitle className="text-2xl font-semibold tabular-nums">
                {metricsLoading ? "—" : (op?.total_assessed ?? 0)}
              </CardTitle>
              <CardAction>
                <Badge variant="outline">
                  <Icons.activity className="mr-1 size-3.5" />
                  {op?.avg_latency_ms ?? 0} ms avg
                </Badge>
              </CardAction>
            </CardHeader>
            <CardFooter className="text-xs text-muted-foreground">
              {op?.completed ?? 0} consultations completed
            </CardFooter>
          </Card>

          <Card>
            <CardHeader>
              <CardDescription>Currently Waiting</CardDescription>
              <CardTitle className="text-2xl font-semibold tabular-nums">
                {queue?.health.total_waiting ?? op?.currently_waiting ?? 0}
              </CardTitle>
              <CardAction>
                {(queue?.health.overdue_count ?? 0) > 0 ? (
                  <Badge variant="destructive">
                    <Icons.warning className="mr-1 size-3.5" />
                    {queue?.health.overdue_count} Overdue
                  </Badge>
                ) : (
                  <Badge variant="outline">On SLA</Badge>
                )}
              </CardAction>
            </CardHeader>
            <CardFooter className="text-xs text-muted-foreground">
              {op?.under_consultation ?? 0} in consultation · Avg wait{" "}
              {op?.avg_wait_minutes ?? 0} min
            </CardFooter>
          </Card>

          <Card>
            <CardHeader>
              <CardDescription>Emergencies Detected (L1–L2)</CardDescription>
              <CardTitle className="text-2xl font-semibold tabular-nums text-red-600 dark:text-red-400">
                {metricsLoading ? "—" : (op?.emergency_cases_detected ?? 0)}
              </CardTitle>
              <CardAction>
                <Badge
                  variant="outline"
                  className="border-red-500/30 text-red-600 dark:text-red-400"
                >
                  Safety-First
                </Badge>
              </CardAction>
            </CardHeader>
            <CardFooter className="text-xs text-muted-foreground">
              Prioritized ahead of routine walk-ins
            </CardFooter>
          </Card>

          <Card>
            <CardHeader>
              <CardDescription>Active Abstentions</CardDescription>
              <CardTitle className="text-2xl font-semibold tabular-nums text-orange-600 dark:text-orange-400">
                {queue?.health.needs_reassessment ?? 0}
              </CardTitle>
              <CardAction>
                <Badge variant="outline">Held at L2</Badge>
              </CardAction>
            </CardHeader>
            <CardFooter className="text-xs text-muted-foreground">
              Awaiting nurse vitals re-measurement
            </CardFooter>
          </Card>
        </div>

        {/* Charts + Live Queue Snapshot */}
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-7">
          <Card className="lg:col-span-4">
            <CardHeader>
              <CardTitle>Triage Acuity Distribution</CardTitle>
              <CardDescription>
                Live breakdown of assessed OPD patients by ESI-style level
              </CardDescription>
            </CardHeader>
            <CardContent className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={op?.by_level ?? []}>
                  <CartesianGrid
                    strokeDasharray="3 3"
                    vertical={false}
                    className="stroke-border"
                  />
                  <XAxis
                    dataKey="level"
                    tickLine={false}
                    axisLine={false}
                    fontSize={12}
                  />
                  <YAxis
                    allowDecimals={false}
                    tickLine={false}
                    axisLine={false}
                    fontSize={12}
                  />
                  <Tooltip />
                  <Bar
                    dataKey="count"
                    fill="var(--primary)"
                    radius={[4, 4, 0, 0]}
                  />
                </BarChart>
              </ResponsiveContainer>
            </CardContent>
          </Card>

          <Card className="lg:col-span-3">
            <CardHeader>
              <CardTitle>Top Priority Waiting</CardTitle>
              <CardDescription>
                Next patients in prioritized doctor queue
              </CardDescription>
              <CardAction>
                <Button
                  render={<Link to="/dashboard/queue" />}
                  variant="ghost"
                  size="sm"
                >
                  View all
                </Button>
              </CardAction>
            </CardHeader>
            <CardContent className="flex flex-col gap-2.5">
              {(queue?.items ?? []).slice(0, 5).map((item) => (
                <div
                  key={item.queue_entry_id}
                  className="flex items-center justify-between gap-2 rounded-lg border p-2.5 text-sm"
                >
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-xs font-semibold">
                        {item.token_id}
                      </span>
                      <TriageBadge level={item.clinical_level} compact />
                      {item.is_abstained && (
                        <Badge
                          variant="outline"
                          className="border-orange-500/40 text-[10px] text-orange-600"
                        >
                          Reassess
                        </Badge>
                      )}
                    </div>
                    <p className="mt-1 truncate text-xs text-muted-foreground">
                      {item.chief_complaint}
                    </p>
                  </div>
                  <div className="shrink-0 text-right text-xs">
                    <div className="font-medium">
                      {item.recommended_department}
                    </div>
                    <div className="text-muted-foreground tabular-nums">
                      {item.waiting_minutes}m
                    </div>
                  </div>
                </div>
              ))}
              {(!queue || queue.items.length === 0) && (
                <p className="py-6 text-center text-sm text-muted-foreground">
                  No patients currently waiting.
                </p>
              )}
            </CardContent>
          </Card>
        </div>
      </div>
    </PageContainer>
  );
}
