"use client";

import { useQuery } from "@tanstack/react-query";
import {
  ArrowUpRight,
  Banknote,
  CircleDollarSign,
  CreditCard,
  GraduationCap,
  PiggyBank,
  ReceiptText,
  Sparkles,
  TrendingUp,
  Users,
  Wallet,
} from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import {
  BranchCollection,
  CollectionTrend,
  IncomeVsExpense,
  PaymentMethodDonut,
} from "@/components/app/charts";
import { StatCard } from "@/components/app/stat-card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Skeleton } from "@/components/ui/skeleton";
import { Table, TBody, TD, TH, THead, TR } from "@/components/ui/table";
import { useWorkspace } from "@/hooks/use-workspace";
import { apiFetch } from "@/lib/api";
import type {
  DashboardCharts,
  DashboardSummary,
  Paginated,
  Payment,
} from "@/lib/types";
import {
  compactCurrency,
  formatCurrency,
  formatDate,
  percent,
  qs,
  titleCase,
} from "@/lib/utils";

export default function DashboardPage() {
  const { schoolId, branchId, academicYearId, isLoading: workspaceLoading } = useWorkspace();
  const [months, setMonths] = useState(12);

  const scope = {
    school_id: schoolId,
    branch_id: branchId,
    academic_year_id: academicYearId,
  };

  const summaryQuery = useQuery({
    queryKey: ["dashboard-summary", scope],
    enabled: !workspaceLoading,
    queryFn: () =>
      apiFetch<DashboardSummary>(`/dashboard/summary${qs(scope)}`),
  });

  const chartsQuery = useQuery({
    queryKey: ["dashboard-charts", scope, months],
    enabled: !workspaceLoading,
    queryFn: () =>
      apiFetch<DashboardCharts>(`/dashboard/charts${qs({ ...scope, months })}`),
  });

  const paymentsQuery = useQuery({
    queryKey: ["dashboard-payments", schoolId, branchId],
    enabled: Boolean(branchId),
    queryFn: () =>
      apiFetch<Paginated<Payment>>(
        `/payments${qs({ page: 1, page_size: 6, branch_id: branchId })}`,
      ),
  });

  const summary = summaryQuery.data;
  const charts = chartsQuery.data;

  if (workspaceLoading || summaryQuery.isLoading) {
    return (
      <div className="space-y-5">
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {Array.from({ length: 4 }).map((_, index) => (
            <Skeleton key={index} className="h-32" />
          ))}
        </div>
        <Skeleton className="h-80" />
      </div>
    );
  }

  if (!summary) return null;

  const hasStudents = summary.total_students > 0;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-brand-600">
            Financial overview
          </p>
          <h2 className="text-xl font-bold tracking-tight text-slate-900">
            {summary.collection_percentage >= 80
              ? "Collections are healthy"
              : summary.collection_percentage >= 50
                ? "Collections need a nudge"
                : "Time to chase pending fees"}
          </h2>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Link href="/students">
            <Button variant="secondary">
              <Users className="h-4 w-4" /> Add student
            </Button>
          </Link>
          <Link href="/payments">
            <Button>
              <CreditCard className="h-4 w-4" /> Record payment
            </Button>
          </Link>
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          label="Fees collected"
          value={formatCurrency(summary.total_collected)}
          hint={`${percent(summary.collection_percentage)} of ${formatCurrency(summary.total_expected_fees)} expected`}
          icon={CircleDollarSign}
          tone="emerald"
        />
        <StatCard
          label="Outstanding"
          value={formatCurrency(summary.outstanding_fees)}
          hint={`${formatCurrency(summary.overdue_fees)} overdue`}
          icon={ReceiptText}
          tone="rose"
        />
        <StatCard
          label="Expenses"
          value={formatCurrency(summary.total_expenses)}
          hint={`${formatCurrency(summary.other_revenue)} other revenue`}
          icon={Wallet}
          tone="amber"
        />
        <StatCard
          label="Operating surplus"
          value={formatCurrency(summary.operating_surplus)}
          hint={`${summary.active_installments} active installments`}
          icon={PiggyBank}
          tone={Number(summary.operating_surplus) >= 0 ? "brand" : "rose"}
        />
      </div>

      {!hasStudents && (
        <Card>
          <EmptyState
            icon={GraduationCap}
            title="Add your first students to bring the dashboard to life"
            description="Create students, assign a fee structure and record payments. Insights update instantly."
            action={
              <Link href="/students">
                <Button>
                  <ArrowUpRight className="h-4 w-4" /> Add students
                </Button>
              </Link>
            }
          />
        </Card>
      )}

      <div className="grid gap-5 xl:grid-cols-3">
        <Card className="xl:col-span-2">
          <CardHeader className="flex-row items-center justify-between gap-3 pb-4">
            <div>
              <CardTitle>Fee collection trend</CardTitle>
              <CardDescription>Collected against installment due months</CardDescription>
            </div>
            <div className="flex rounded-xl bg-slate-100 p-0.5 text-xs font-semibold">
              {[6, 12].map((value) => (
                <button
                  key={value}
                  type="button"
                  onClick={() => setMonths(value)}
                  className={
                    months === value
                      ? "rounded-lg bg-white px-2.5 py-1 text-slate-900 shadow-sm"
                      : "px-2.5 py-1 text-slate-500 hover:text-slate-700"
                  }
                >
                  {value}m
                </button>
              ))}
            </div>
          </CardHeader>
          <CardContent className="pt-0">
            {charts ? (
              <CollectionTrend data={charts.fee_collection_trend} height={270} />
            ) : (
              <Skeleton className="h-[270px]" />
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardTitle>Payment methods</CardTitle>
            <CardDescription>How families are paying</CardDescription>
          </CardHeader>
          <CardContent className="pt-0">
            {charts ? (
              <PaymentMethodDonut data={charts.payment_method_distribution} height={270} />
            ) : (
              <Skeleton className="h-[270px]" />
            )}
          </CardContent>
        </Card>
      </div>

      <div className="grid gap-5 xl:grid-cols-2">
        <Card>
          <CardHeader className="pb-2">
            <CardTitle>Income vs expenses</CardTitle>
            <CardDescription>Monthly net movement</CardDescription>
          </CardHeader>
          <CardContent className="pt-0">
            {charts ? (
              <IncomeVsExpense data={charts.income_vs_expenses} height={260} />
            ) : (
              <Skeleton className="h-[260px]" />
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardTitle>Branch collection</CardTitle>
            <CardDescription>Expected vs collected by branch</CardDescription>
          </CardHeader>
          <CardContent className="pt-0">
            {charts && charts.branch_performance.length > 0 ? (
              <BranchCollection data={charts.branch_performance} height={260} />
            ) : (
              <EmptyState
                icon={Banknote}
                title="No branch activity yet"
                description="Collections will appear once fees are assigned."
              />
            )}
          </CardContent>
        </Card>
      </div>

      <div className="grid gap-5 xl:grid-cols-3">
        <Card className="xl:col-span-2">
          <CardHeader className="flex-row items-center justify-between pb-3">
            <div>
              <CardTitle>Recent payments</CardTitle>
              <CardDescription>Latest receipts across your school</CardDescription>
            </div>
            <Link
              href="/payments"
              className="text-xs font-semibold text-brand-600 hover:text-brand-700"
            >
              View all
            </Link>
          </CardHeader>
          <CardContent className="p-0">
            {paymentsQuery.data && paymentsQuery.data.items.length > 0 ? (
              <Table>
                <THead>
                  <TR>
                    <TH>Student</TH>
                    <TH>Amount</TH>
                    <TH>Method</TH>
                    <TH>Status</TH>
                    <TH>Date</TH>
                  </TR>
                </THead>
                <TBody>
                  {paymentsQuery.data.items.map((payment) => (
                    <TR key={payment.id}>
                      <TD>
                        <p className="font-medium text-slate-800">
                          {payment.student_name ?? "Student"}
                        </p>
                        <p className="text-xs text-slate-400">
                          {payment.receipt_no ?? "No receipt"}
                        </p>
                      </TD>
                      <TD className="font-semibold text-slate-800">
                        {formatCurrency(payment.amount)}
                      </TD>
                      <TD>{titleCase(payment.method)}</TD>
                      <TD>
                        <Badge tone={payment.status} />
                      </TD>
                      <TD className="text-xs">
                        {formatDate(payment.paid_at ?? payment.created_at)}
                      </TD>
                    </TR>
                  ))}
                </TBody>
              </Table>
            ) : (
              <EmptyState
                icon={CreditCard}
                title="No payments yet"
                description="Record your first payment to see it here."
                action={
                  <Link href="/payments">
                    <Button size="sm">Record payment</Button>
                  </Link>
                }
              />
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-3">
            <CardTitle>Class collection</CardTitle>
            <CardDescription>Top performing classes</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3 pt-0">
            {charts && charts.class_collection.length > 0 ? (
              charts.class_collection.slice(0, 6).map((row) => {
                const expected = Number(row.expected ?? 0);
                const collected = Number(row.collected ?? 0);
                const ratio = expected > 0 ? Math.min(100, (collected / expected) * 100) : 0;
                return (
                  <div key={String(row.class_id)}>
                    <div className="mb-1 flex items-center justify-between text-xs">
                      <span className="font-medium text-slate-700">{String(row.class)}</span>
                      <span className="text-slate-500">
                        {compactCurrency(collected)} / {compactCurrency(expected)}
                      </span>
                    </div>
                    <div className="h-2 overflow-hidden rounded-full bg-slate-100">
                      <div
                        className="h-full rounded-full bg-brand-500 transition-all"
                        style={{ width: `${ratio}%` }}
                      />
                    </div>
                  </div>
                );
              })
            ) : (
              <EmptyState
                icon={TrendingUp}
                title="No class data yet"
                description="Assign fee structures to classes to compare collection."
              />
            )}
          </CardContent>
        </Card>
      </div>

      <Card className="overflow-hidden border-brand-100 bg-gradient-to-r from-brand-600 to-indigo-500 text-white">
        <div className="flex flex-wrap items-center justify-between gap-4 p-6">
          <div className="flex items-start gap-3">
            <span className="flex h-10 w-10 items-center justify-center rounded-2xl bg-white/15">
              <Sparkles className="h-5 w-5" />
            </span>
            <div>
              <p className="font-semibold">Ask your finance copilot anything</p>
              <p className="text-sm text-indigo-100">
                “Which classes have the highest outstanding fees this term?”
              </p>
            </div>
          </div>
          <Link href="/assistant">
            <Button variant="secondary" className="bg-white/95 text-brand-700 hover:bg-white">
              Open assistant <ArrowUpRight className="h-4 w-4" />
            </Button>
          </Link>
        </div>
      </Card>
    </div>
  );
}
