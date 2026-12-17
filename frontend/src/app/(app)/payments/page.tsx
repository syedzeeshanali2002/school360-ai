"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  CreditCard,
  Download,
  Plus,
  ReceiptText,
  RotateCcw,
  Search,
} from "lucide-react";
import { useSearchParams } from "next/navigation";
import { Suspense, useMemo, useState } from "react";
import { toast } from "sonner";

import { Pagination } from "@/components/app/pagination";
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
import { Textarea } from "@/components/ui/textarea";
import { useWorkspace } from "@/hooks/use-workspace";
import {
  ApiError,
  apiDownload,
  apiFetch,
  saveBlob,
} from "@/lib/api";
import type {
  Paginated,
  Payment,
  Student,
  StudentLedger,
} from "@/lib/types";
import { formatCurrency, formatDate, qs, todayISO, titleCase } from "@/lib/utils";

const methods = ["cash", "upi", "card", "netbanking", "cheque", "bank_transfer", "razorpay", "other"];
const statuses = ["success", "pending", "partially_refunded", "refunded", "failed"];

function PaymentsContent() {
  const searchParams = useSearchParams();
  const initialStudent = searchParams.get("student_id") ?? "";
  const { schoolId, branchId } = useWorkspace();
  const queryClient = useQueryClient();

  const [page, setPage] = useState(1);
  const [status, setStatus] = useState("");
  const [method, setMethod] = useState("");
  const [studentFilter, setStudentFilter] = useState(initialStudent);
  const [recordOpen, setRecordOpen] = useState(Boolean(initialStudent));
  const [detail, setDetail] = useState<Payment | null>(null);
  const [refundTarget, setRefundTarget] = useState<Payment | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [form, setForm] = useState({
    student_id: initialStudent,
    amount: "",
    method: "cash",
    reference: "",
    notes: "",
    paid_at: `${todayISO()}T10:00`,
  });
  const [refundForm, setRefundForm] = useState({ amount: "", reason: "" });

  const studentsQuery = useQuery({
    queryKey: ["students-picker", schoolId],
    enabled: Boolean(schoolId),
    queryFn: () =>
      apiFetch<Paginated<Student>>(
        `/students${qs({ school_id: schoolId, page_size: 200, status: "active" })}`,
      ),
  });

  const ledgerQuery = useQuery({
    queryKey: ["student-ledger", form.student_id],
    enabled: Boolean(form.student_id) && recordOpen,
    queryFn: () => apiFetch<StudentLedger>(`/students/${form.student_id}/ledger`),
  });

  const paymentsQuery = useQuery({
    queryKey: ["payments", { schoolId, branchId, studentFilter, status, method, page }],
    enabled: Boolean(schoolId),
    queryFn: () =>
      apiFetch<Paginated<Payment>>(
        `/payments${qs({
          page,
          page_size: 20,
          branch_id: branchId,
          student_id: studentFilter || undefined,
          status: status || undefined,
          method: method || undefined,
        })}`,
      ),
  });

  const studentMap = useMemo(() => {
    const map = new Map<string, Student>();
    for (const student of studentsQuery.data?.items ?? []) map.set(student.id, student);
    return map;
  }, [studentsQuery.data]);

  const recordMutation = useMutation({
    mutationFn: () =>
      apiFetch<Payment>("/payments", {
        method: "POST",
        body: JSON.stringify({
          student_id: form.student_id,
          amount: Number(form.amount).toFixed(2),
          method: form.method,
          reference: form.reference.trim() || null,
          notes: form.notes.trim() || null,
          paid_at: form.paid_at ? new Date(form.paid_at).toISOString() : null,
          idempotency_key: globalThis.crypto?.randomUUID?.() ?? `pay-${Date.now()}-${Math.random()}`,
        }),
      }),
    onSuccess: (payment) => {
      toast.success(`Payment recorded · ${payment.receipt_no ?? ""}`.trim());
      setRecordOpen(false);
      setForm({
        student_id: "",
        amount: "",
        method: "cash",
        reference: "",
        notes: "",
        paid_at: `${todayISO()}T10:00`,
      });
      void queryClient.invalidateQueries({ queryKey: ["payments"] });
      void queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] });
      void queryClient.invalidateQueries({ queryKey: ["dashboard-charts"] });
      void queryClient.invalidateQueries({ queryKey: ["dashboard-payments"] });
      void queryClient.invalidateQueries({ queryKey: ["student-ledger"] });
    },
    onError: (err) =>
      setError(err instanceof ApiError ? err.message : "Unable to record payment"),
  });

  const refundMutation = useMutation({
    mutationFn: () =>
      apiFetch(`/payments/${refundTarget?.id}/refund`, {
        method: "POST",
        body: JSON.stringify({
          amount: Number(refundForm.amount).toFixed(2),
          reason: refundForm.reason.trim() || null,
        }),
      }),
    onSuccess: () => {
      toast.success("Refund recorded");
      setRefundTarget(null);
      setRefundForm({ amount: "", reason: "" });
      void queryClient.invalidateQueries({ queryKey: ["payments"] });
      void queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] });
      void queryClient.invalidateQueries({ queryKey: ["student-ledger"] });
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Unable to refund"),
  });

  async function downloadReceipt(payment: Payment) {
    try {
      const { blob, filename } = await apiDownload(`/payments/${payment.id}/receipt`);
      saveBlob(blob, filename);
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Unable to download receipt");
    }
  }

  const ledger = ledgerQuery.data;
  const data = paymentsQuery.data;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold tracking-tight text-slate-900">Payments</h2>
          <p className="text-sm text-slate-500">Record collections, refunds and receipts.</p>
        </div>
        <Button
          onClick={() => {
            setError(null);
            setRecordOpen(true);
          }}
        >
          <Plus className="h-4 w-4" /> Record payment
        </Button>
      </div>

      <Card>
        <div className="flex flex-wrap items-center gap-2 border-b border-slate-100 p-4">
          <div className="relative min-w-[220px] flex-1">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <Select
              aria-label="Filter by student"
              value={studentFilter}
              onChange={(event) => {
                setStudentFilter(event.target.value);
                setPage(1);
              }}
              className="pl-9"
            >
              <option value="">All students</option>
              {(studentsQuery.data?.items ?? []).map((student) => (
                <option key={student.id} value={student.id}>
                  {student.first_name} {student.last_name} · {student.admission_no}
                </option>
              ))}
            </Select>
          </div>
          <Select
            aria-label="Filter by status"
            value={status}
            onChange={(event) => {
              setStatus(event.target.value);
              setPage(1);
            }}
            className="w-40"
          >
            <option value="">All statuses</option>
            {statuses.map((value) => (
              <option key={value} value={value}>
                {titleCase(value)}
              </option>
            ))}
          </Select>
          <Select
            aria-label="Filter by method"
            value={method}
            onChange={(event) => {
              setMethod(event.target.value);
              setPage(1);
            }}
            className="w-36"
          >
            <option value="">All methods</option>
            {methods.map((value) => (
              <option key={value} value={value}>
                {titleCase(value)}
              </option>
            ))}
          </Select>
        </div>

        {paymentsQuery.isLoading ? (
          <div className="space-y-2 p-4">
            {Array.from({ length: 6 }).map((_, index) => (
              <Skeleton key={index} className="h-12" />
            ))}
          </div>
        ) : data && data.items.length > 0 ? (
          <>
            <Table>
              <THead>
                <TR>
                  <TH>Receipt</TH>
                  <TH>Student</TH>
                  <TH>Amount</TH>
                  <TH>Method</TH>
                  <TH>Status</TH>
                  <TH>Paid on</TH>
                  <TH className="text-right">Actions</TH>
                </TR>
              </THead>
              <TBody>
                {data.items.map((payment) => (
                  <TR key={payment.id}>
                    <TD>
                      <button
                        type="button"
                        onClick={() => setDetail(payment)}
                        className="font-medium text-brand-600 hover:text-brand-700"
                      >
                        {payment.receipt_no ?? payment.id.slice(0, 8)}
                      </button>
                    </TD>
                    <TD>
                      {payment.student_name ??
                        (studentMap.get(payment.student_id)
                          ? `${studentMap.get(payment.student_id)?.first_name} ${studentMap.get(payment.student_id)?.last_name}`
                          : "Student")}
                    </TD>
                    <TD className="font-semibold text-slate-800">
                      {formatCurrency(payment.amount)}
                    </TD>
                    <TD>{titleCase(payment.method)}</TD>
                    <TD>
                      <Badge tone={payment.status} />
                    </TD>
                    <TD>{formatDate(payment.paid_at ?? payment.created_at)}</TD>
                    <TD className="text-right">
                      <div className="flex justify-end gap-1">
                        <Button
                          variant="ghost"
                          size="icon"
                          title="Download receipt"
                          onClick={() => void downloadReceipt(payment)}
                        >
                          <Download className="h-4 w-4" />
                        </Button>
                        {payment.status === "success" && (
                          <Button
                            variant="ghost"
                            size="icon"
                            title="Refund"
                            onClick={() => {
                              setRefundTarget(payment);
                              setRefundForm({ amount: payment.amount, reason: "" });
                            }}
                          >
                            <RotateCcw className="h-4 w-4" />
                          </Button>
                        )}
                      </div>
                    </TD>
                  </TR>
                ))}
              </TBody>
            </Table>
            <Pagination page={data.page} pages={data.pages} total={data.total} onPage={setPage} />
          </>
        ) : (
          <EmptyState
            icon={CreditCard}
            title="No payments found"
            description="Record a payment or adjust filters."
            action={
              <Button size="sm" onClick={() => setRecordOpen(true)}>
                <Plus className="h-4 w-4" /> Record payment
              </Button>
            }
          />
        )}
      </Card>

      <Dialog
        open={recordOpen}
        onOpenChange={(value) => {
          setRecordOpen(value);
          setError(null);
        }}
        title="Record payment"
        description="Cash, UPI, cheque or bank transfer — automatically allocated oldest first."
        className="max-w-lg"
      >
        <form
          className="space-y-4"
          onSubmit={(event) => {
            event.preventDefault();
            setError(null);
            if (Number(form.amount) <= 0) {
              setError("Enter a payment amount greater than zero.");
              return;
            }
            recordMutation.mutate();
          }}
        >
          {error && (
            <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
              {error}
            </div>
          )}
          <div className="space-y-1.5">
            <Label htmlFor="student">Student</Label>
            <Select
              id="student"
              required
              value={form.student_id}
              onChange={(event) =>
                setForm((current) => ({ ...current, student_id: event.target.value }))
              }
            >
              <option value="">Select student</option>
              {(studentsQuery.data?.items ?? []).map((student) => (
                <option key={student.id} value={student.id}>
                  {student.first_name} {student.last_name} · {student.admission_no}
                </option>
              ))}
            </Select>
            {ledger && (
              <p className="text-xs text-slate-500">
                Outstanding {formatCurrency(ledger.total_balance)} · overdue{" "}
                {formatCurrency(ledger.overdue_amount)}
                {Number(ledger.total_balance) > 0 && (
                  <button
                    type="button"
                    className="ml-2 font-semibold text-brand-600"
                    onClick={() =>
                      setForm((current) => ({
                        ...current,
                        amount: String(ledger.total_balance),
                      }))
                    }
                  >
                    Pay full balance
                  </button>
                )}
              </p>
            )}
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label htmlFor="amount">Amount</Label>
              <Input
                id="amount"
                type="number"
                min="0.01"
                step="0.01"
                required
                value={form.amount}
                onChange={(event) =>
                  setForm((current) => ({ ...current, amount: event.target.value }))
                }
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="method">Method</Label>
              <Select
                id="method"
                value={form.method}
                onChange={(event) =>
                  setForm((current) => ({ ...current, method: event.target.value }))
                }
              >
                {methods.map((value) => (
                  <option key={value} value={value}>
                    {titleCase(value)}
                  </option>
                ))}
              </Select>
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="paid_at">Paid at</Label>
              <Input
                id="paid_at"
                type="datetime-local"
                value={form.paid_at}
                onChange={(event) =>
                  setForm((current) => ({ ...current, paid_at: event.target.value }))
                }
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="reference">Reference</Label>
              <Input
                id="reference"
                placeholder="UPI ref / cheque no"
                value={form.reference}
                onChange={(event) =>
                  setForm((current) => ({ ...current, reference: event.target.value }))
                }
              />
            </div>
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="notes">Notes</Label>
            <Textarea
              id="notes"
              rows={2}
              placeholder="Optional internal note"
              value={form.notes}
              onChange={(event) =>
                setForm((current) => ({ ...current, notes: event.target.value }))
              }
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setRecordOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={recordMutation.isPending || !form.student_id}>
              {recordMutation.isPending ? "Recording…" : "Record payment"}
            </Button>
          </div>
        </form>
      </Dialog>

      <Dialog
        open={Boolean(detail)}
        onOpenChange={(value) => !value && setDetail(null)}
        title={`Payment ${detail?.receipt_no ?? ""}`}
        description="Allocation and receipt details."
      >
        {detail && (
          <div className="space-y-4 text-sm">
            <div className="grid grid-cols-2 gap-3">
              <div className="rounded-xl bg-slate-50 p-3">
                <p className="text-xs text-slate-500">Amount</p>
                <p className="text-lg font-semibold">{formatCurrency(detail.amount)}</p>
              </div>
              <div className="rounded-xl bg-slate-50 p-3">
                <p className="text-xs text-slate-500">Status</p>
                <Badge tone={detail.status} />
              </div>
              <div className="rounded-xl bg-slate-50 p-3">
                <p className="text-xs text-slate-500">Method</p>
                <p className="font-medium">{titleCase(detail.method)}</p>
              </div>
              <div className="rounded-xl bg-slate-50 p-3">
                <p className="text-xs text-slate-500">Paid on</p>
                <p className="font-medium">{formatDate(detail.paid_at)}</p>
              </div>
            </div>
            <div>
              <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
                Allocations
              </p>
              {detail.allocations.length > 0 ? (
                <div className="space-y-2">
                  {detail.allocations.map((allocation) => (
                    <div
                      key={allocation.id}
                      className="flex items-center justify-between rounded-xl border border-slate-100 px-3 py-2"
                    >
                      <span className="text-xs text-slate-500">
                        {allocation.fee_installment_id.slice(0, 8)}
                      </span>
                      <span className="font-semibold">{formatCurrency(allocation.amount)}</span>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-slate-400">No allocations (advance payment).</p>
              )}
            </div>
            <Button
              variant="secondary"
              className="w-full"
              onClick={() => void downloadReceipt(detail)}
            >
              <Download className="h-4 w-4" /> Download receipt
            </Button>
          </div>
        )}
      </Dialog>

      <Dialog
        open={Boolean(refundTarget)}
        onOpenChange={(value) => !value && setRefundTarget(null)}
        title="Refund payment"
        description="Refunds reverse allocations and post a reversing ledger entry."
      >
        <form
          className="space-y-4"
          onSubmit={(event) => {
            event.preventDefault();
            refundMutation.mutate();
          }}
        >
          <div className="space-y-1.5">
            <Label htmlFor="refund_amount">Amount</Label>
            <Input
              id="refund_amount"
              type="number"
              min="0.01"
              step="0.01"
              max={refundTarget?.amount}
              required
              value={refundForm.amount}
              onChange={(event) =>
                setRefundForm((current) => ({ ...current, amount: event.target.value }))
              }
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="refund_reason">Reason</Label>
            <Textarea
              id="refund_reason"
              rows={2}
              value={refundForm.reason}
              onChange={(event) =>
                setRefundForm((current) => ({ ...current, reason: event.target.value }))
              }
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setRefundTarget(null)}>
              Cancel
            </Button>
            <Button type="submit" variant="danger" disabled={refundMutation.isPending}>
              {refundMutation.isPending ? "Refunding…" : "Refund"}
            </Button>
          </div>
        </form>
      </Dialog>

      <Card>
        <CardHeader className="flex-row items-center gap-2 pb-2">
          <ReceiptText className="h-4 w-4 text-brand-600" />
          <div>
            <CardTitle>Payment tips</CardTitle>
            <CardDescription>Receipts are PDF and shared with parents automatically.</CardDescription>
          </div>
        </CardHeader>
      </Card>
    </div>
  );
}

export default function PaymentsPage() {
  return (
    <Suspense
      fallback={
        <div className="space-y-4">
          <Skeleton className="h-10 w-48" />
          <Skeleton className="h-96" />
        </div>
      }
    >
      <PaymentsContent />
    </Suspense>
  );
}
