"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowLeft,
  BadgeIndianRupee,
  CalendarClock,
  CreditCard,
  Mail,
  Phone,
  Plus,
  ReceiptText,
  Users,
  Wallet,
} from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useMemo, useState } from "react";
import { toast } from "sonner";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Dialog } from "@/components/ui/dialog";
import { EmptyState } from "@/components/ui/empty-state";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { Table, TBody, TD, TH, THead, TR } from "@/components/ui/table";
import { useWorkspace } from "@/hooks/use-workspace";
import { ApiError, apiFetch } from "@/lib/api";
import type {
  FeeStructure,
  Student,
  StudentLedger,
} from "@/lib/types";
import { formatCurrency, formatDate, qs, titleCase } from "@/lib/utils";

export default function StudentDetailPage() {
  const params = useParams<{ id: string }>();
  const studentId = params.id;
  const { schoolId, branchId, academicYearId, classes } = useWorkspace();
  const queryClient = useQueryClient();
  const [assignOpen, setAssignOpen] = useState(false);
  const [structureId, setStructureId] = useState("");
  const [negotiatedTotal, setNegotiatedTotal] = useState("");
  const [error, setError] = useState<string | null>(null);

  const studentQuery = useQuery({
    queryKey: ["student", studentId],
    queryFn: () => apiFetch<Student>(`/students/${studentId}`),
  });

  const ledgerQuery = useQuery({
    queryKey: ["student-ledger", studentId, academicYearId],
    queryFn: () =>
      apiFetch<StudentLedger>(
        `/students/${studentId}/ledger${qs({ academic_year_id: academicYearId })}`,
      ),
  });

  const structuresQuery = useQuery({
    queryKey: ["fee-structures", schoolId, branchId, academicYearId],
    enabled: assignOpen && Boolean(schoolId),
    queryFn: () =>
      apiFetch<FeeStructure[]>(
        `/fee-structures${qs({
          school_id: schoolId,
          branch_id: branchId,
          academic_year_id: academicYearId,
          is_active: true,
        })}`,
      ),
  });

  const assignMutation = useMutation({
    mutationFn: () =>
      apiFetch("/fee-assignments", {
        method: "POST",
        body: JSON.stringify({
          student_id: studentId,
          fee_structure_id: structureId,
          negotiated_total: negotiatedTotal.trim() ? Number(negotiatedTotal).toFixed(2) : null,
        }),
      }),
    onSuccess: () => {
      toast.success("Fee structure assigned");
      setAssignOpen(false);
      setStructureId("");
      setNegotiatedTotal("");
      void queryClient.invalidateQueries({ queryKey: ["student-ledger", studentId] });
      void queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] });
      void queryClient.invalidateQueries({ queryKey: ["dashboard-charts"] });
    },
    onError: (err) => {
      setError(err instanceof ApiError ? err.message : "Unable to assign fee structure");
    },
  });

  const classLabel = useMemo(() => {
    const student = studentQuery.data;
    if (!student?.class_id) return "Unassigned";
    const found = classes.find((item) => item.id === student.class_id);
    return found ? `${found.name}${found.section ? ` · ${found.section}` : ""}` : "Assigned";
  }, [studentQuery.data, classes]);

  const student = studentQuery.data;
  const ledger = ledgerQuery.data;
  const selectedStructure = (structuresQuery.data ?? []).find((item) => item.id === structureId);
  const planTotal = Number(selectedStructure?.total_amount ?? 0);
  const agreedTotal = negotiatedTotal.trim() ? Number(negotiatedTotal) : planTotal;
  const invalidAgreement =
    Boolean(negotiatedTotal.trim()) &&
    (!Number.isFinite(agreedTotal) || agreedTotal < 0 || agreedTotal > planTotal);

  if (studentQuery.isLoading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-8 w-40" />
        <Skeleton className="h-48" />
        <Skeleton className="h-72" />
      </div>
    );
  }

  if (!student) {
    return (
      <Card>
        <EmptyState icon={Users} title="Student not found" description="It may have been removed." />
      </Card>
    );
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <Link href="/students">
            <Button variant="secondary" size="icon" aria-label="Back to students">
              <ArrowLeft className="h-4 w-4" />
            </Button>
          </Link>
          <div>
            <h2 className="text-xl font-bold tracking-tight text-slate-900">
              {student.first_name} {student.last_name}
            </h2>
            <p className="text-sm text-slate-500">
              {student.admission_no} · {classLabel}
            </p>
          </div>
          <Badge tone={student.status} />
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="secondary" onClick={() => setAssignOpen(true)}>
            <Plus className="h-4 w-4" /> Assign fee
          </Button>
          <Link href={`/payments${qs({ student_id: student.id })}`}>
            <Button>
              <CreditCard className="h-4 w-4" /> Record payment
            </Button>
          </Link>
        </div>
      </div>

      {ledger && (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <Card className="p-5">
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Assigned</p>
            <p className="mt-2 text-2xl font-bold text-slate-900">
              {formatCurrency(ledger.total_assigned)}
            </p>
            <p className="mt-1 text-xs text-slate-500">
              after {formatCurrency(ledger.total_discount)} discounts
            </p>
          </Card>
          <Card className="p-5">
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Paid</p>
            <p className="mt-2 text-2xl font-bold text-emerald-600">
              {formatCurrency(ledger.total_paid)}
            </p>
            <p className="mt-1 text-xs text-slate-500">{ledger.payments.length} payments</p>
          </Card>
          <Card className="p-5">
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Balance</p>
            <p className="mt-2 text-2xl font-bold text-slate-900">
              {formatCurrency(ledger.total_balance)}
            </p>
            <p className="mt-1 text-xs text-slate-500">
              {ledger.installments.filter((i) => i.status !== "paid").length} installments open
            </p>
          </Card>
          <Card className="p-5">
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Overdue</p>
            <p className="mt-2 text-2xl font-bold text-rose-600">
              {formatCurrency(ledger.overdue_amount)}
            </p>
            <p className="mt-1 text-xs text-slate-500">needs follow-up</p>
          </Card>
        </div>
      )}

      <div className="grid gap-5 xl:grid-cols-3">
        <Card className="xl:col-span-2">
          <CardHeader className="pb-3">
            <CardTitle>Installments</CardTitle>
            <CardDescription>Fee schedule and payment status</CardDescription>
          </CardHeader>
          <CardContent className="p-0">
            {ledgerQuery.isLoading ? (
              <div className="space-y-2 p-4">
                {Array.from({ length: 4 }).map((_, index) => (
                  <Skeleton key={index} className="h-10" />
                ))}
              </div>
            ) : ledger && ledger.installments.length > 0 ? (
              <Table>
                <THead>
                  <TR>
                    <TH>Installment</TH>
                    <TH>Due date</TH>
                    <TH>Amount</TH>
                    <TH>Paid</TH>
                    <TH>Balance</TH>
                    <TH>Status</TH>
                  </TR>
                </THead>
                <TBody>
                  {ledger.installments.map((installment) => (
                    <TR key={installment.id}>
                      <TD>
                        <p className="font-medium text-slate-800">{installment.name}</p>
                        <p className="text-xs text-slate-400">#{installment.sequence}</p>
                      </TD>
                      <TD>{formatDate(installment.due_date)}</TD>
                      <TD>{formatCurrency(installment.amount)}</TD>
                      <TD>{formatCurrency(installment.paid_amount)}</TD>
                      <TD className="font-semibold text-slate-800">
                        {formatCurrency(installment.balance)}
                      </TD>
                      <TD>
                        <Badge tone={installment.status} />
                      </TD>
                    </TR>
                  ))}
                </TBody>
              </Table>
            ) : (
              <EmptyState
                icon={CalendarClock}
                title="No fee structure assigned"
                description="Assign a fee structure to generate installments."
                action={
                  <Button size="sm" onClick={() => setAssignOpen(true)}>
                    <Plus className="h-4 w-4" /> Assign fee
                  </Button>
                }
              />
            )}
          </CardContent>
        </Card>

        <div className="space-y-5">
          <Card>
            <CardHeader className="pb-3">
              <CardTitle>Profile</CardTitle>
              <CardDescription>Student and guardian details</CardDescription>
            </CardHeader>
            <CardContent className="space-y-3 pt-0 text-sm">
              <div className="flex justify-between gap-3">
                <span className="text-slate-500">Admission no</span>
                <span className="font-medium text-slate-800">{student.admission_no}</span>
              </div>
              <div className="flex justify-between gap-3">
                <span className="text-slate-500">Class</span>
                <span className="font-medium text-slate-800">{classLabel}</span>
              </div>
              <div className="flex justify-between gap-3">
                <span className="text-slate-500">Gender</span>
                <span className="font-medium text-slate-800">
                  {student.gender ? titleCase(student.gender) : "—"}
                </span>
              </div>
              <div className="flex justify-between gap-3">
                <span className="text-slate-500">Date of birth</span>
                <span className="font-medium text-slate-800">{formatDate(student.date_of_birth)}</span>
              </div>
              <div className="flex justify-between gap-3">
                <span className="text-slate-500">Enrolled</span>
                <span className="font-medium text-slate-800">{formatDate(student.enrollment_date)}</span>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-3">
              <CardTitle>Guardians</CardTitle>
              <CardDescription>Primary contacts for reminders</CardDescription>
            </CardHeader>
            <CardContent className="space-y-3 pt-0">
              {student.parents.length > 0 ? (
                student.parents.map((parent) => (
                  <div key={parent.id} className="rounded-xl border border-slate-100 bg-slate-50/60 p-3">
                    <div className="flex items-center justify-between">
                      <p className="text-sm font-semibold text-slate-800">{parent.full_name}</p>
                      {parent.is_primary && <Badge tone="active">Primary</Badge>}
                    </div>
                    <div className="mt-1 space-y-1 text-xs text-slate-500">
                      {parent.phone && (
                        <p className="flex items-center gap-1.5">
                          <Phone className="h-3 w-3" /> {parent.phone}
                        </p>
                      )}
                      {parent.email && (
                        <p className="flex items-center gap-1.5">
                          <Mail className="h-3 w-3" /> {parent.email}
                        </p>
                      )}
                    </div>
                  </div>
                ))
              ) : (
                <p className="text-sm text-slate-400">No guardians on file.</p>
              )}
            </CardContent>
          </Card>
        </div>
      </div>

      <Card>
        <CardHeader className="pb-3">
          <CardTitle>Payment history</CardTitle>
          <CardDescription>All payments recorded for this student</CardDescription>
        </CardHeader>
        <CardContent className="p-0">
          {ledger && ledger.payments.length > 0 ? (
            <Table>
              <THead>
                <TR>
                  <TH>Receipt</TH>
                  <TH>Amount</TH>
                  <TH>Method</TH>
                  <TH>Status</TH>
                  <TH>Paid on</TH>
                </TR>
              </THead>
              <TBody>
                {ledger.payments.map((payment) => (
                  <TR key={payment.id}>
                    <TD className="font-medium text-slate-700">
                      {payment.receipt_no ?? "—"}
                    </TD>
                    <TD>{formatCurrency(payment.amount)}</TD>
                    <TD>{titleCase(payment.method)}</TD>
                    <TD>
                      <Badge tone={payment.status} />
                    </TD>
                    <TD>{formatDate(payment.paid_at)}</TD>
                  </TR>
                ))}
              </TBody>
            </Table>
          ) : (
            <EmptyState
              icon={ReceiptText}
              title="No payments yet"
              description="Payments appear here once collected."
            />
          )}
        </CardContent>
      </Card>

      <div className="grid gap-4 sm:grid-cols-2">
        <Card className="flex items-center gap-3 p-5">
          <span className="flex h-10 w-10 items-center justify-center rounded-2xl bg-emerald-50 text-emerald-600">
            <Wallet className="h-5 w-5" />
          </span>
          <div>
            <p className="text-xs uppercase tracking-wide text-slate-500">Scholarship</p>
            <p className="text-lg font-semibold text-slate-900">
              {formatCurrency(ledger?.total_scholarship ?? 0)}
            </p>
          </div>
        </Card>
        <Card className="flex items-center gap-3 p-5">
          <span className="flex h-10 w-10 items-center justify-center rounded-2xl bg-amber-50 text-amber-600">
            <BadgeIndianRupee className="h-5 w-5" />
          </span>
          <div>
            <p className="text-xs uppercase tracking-wide text-slate-500">Waiver</p>
            <p className="text-lg font-semibold text-slate-900">
              {formatCurrency(ledger?.total_waiver ?? 0)}
            </p>
          </div>
        </Card>
      </div>

      <Dialog
        open={assignOpen}
        onOpenChange={(value) => {
          setAssignOpen(value);
          setError(null);
        }}
        title="Assign fee structure"
        description="Generate installments from an active fee plan. Agree a different fee for this student in one step."
      >
        <div className="space-y-4">
          {error && (
            <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
              {error}
            </div>
          )}
          <div className="space-y-1.5">
            <Label htmlFor="structure">Fee structure</Label>
            <Select
              id="structure"
              value={structureId}
              onChange={(event) => setStructureId(event.target.value)}
            >
              <option value="">Select a fee structure</option>
              {(structuresQuery.data ?? []).map((structure) => (
                <option key={structure.id} value={structure.id}>
                  {structure.name} · {formatCurrency(structure.total_amount)}
                </option>
              ))}
            </Select>
            {structuresQuery.data?.length === 0 && (
              <p className="text-xs text-slate-500">
                No active fee structures.{" "}
                <Link href="/fees" className="font-semibold text-brand-600">
                  Create one
                </Link>
                .
              </p>
            )}
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="negotiated_total">Agreed fee for this student (optional)</Label>
            <Input
              id="negotiated_total"
              type="number"
              min="0"
              step="0.01"
              disabled={!structureId}
              placeholder={structureId ? `Plan total ${formatCurrency(planTotal)}` : "Select a plan first"}
              value={negotiatedTotal}
              onChange={(event) => setNegotiatedTotal(event.target.value)}
            />
            <p className="text-xs text-slate-500">
              {selectedStructure
                ? `Plan total ${formatCurrency(planTotal)} · student pays ${formatCurrency(invalidAgreement ? 0 : agreedTotal)}`
                : "Leave blank to use the plan total."}
            </p>
            {invalidAgreement && (
              <p className="text-xs text-rose-600">
                Enter an amount from 0 up to the plan total.
              </p>
            )}
          </div>
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setAssignOpen(false)}>
              Cancel
            </Button>
            <Button
              disabled={!structureId || invalidAgreement || assignMutation.isPending}
              onClick={() => assignMutation.mutate()}
            >
              {assignMutation.isPending ? "Assigning…" : "Assign structure"}
            </Button>
          </div>
        </div>
      </Dialog>
    </div>
  );
}
