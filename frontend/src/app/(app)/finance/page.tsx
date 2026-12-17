"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowDownLeft,
  ArrowUpRight,
  BookOpen,
  Landmark,
  Plus,
  Wallet,
} from "lucide-react";
import { useMemo, useState } from "react";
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
import { ApiError, apiFetch } from "@/lib/api";
import type {
  Category,
  DashboardSummary,
  Expense,
  JournalEntry,
  Paginated,
  Revenue,
} from "@/lib/types";
import { formatCurrency, formatDate, qs, titleCase, todayISO } from "@/lib/utils";

type Tab = "expenses" | "revenue" | "ledger";

export default function FinancePage() {
  const { schoolId, branchId } = useWorkspace();
  const queryClient = useQueryClient();
  const [tab, setTab] = useState<Tab>("expenses");
  const [expensePage, setExpensePage] = useState(1);
  const [revenuePage, setRevenuePage] = useState(1);
  const [expenseOpen, setExpenseOpen] = useState(false);
  const [revenueOpen, setRevenueOpen] = useState(false);
  const [journalDetail, setJournalDetail] = useState<JournalEntry | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [expenseForm, setExpenseForm] = useState({
    amount: "",
    category_id: "",
    expense_date: todayISO(),
    vendor: "",
    description: "",
    status: "paid",
  });
  const [revenueForm, setRevenueForm] = useState({
    amount: "",
    category_id: "",
    entry_date: todayISO(),
    source: "",
    description: "",
    status: "received",
  });

  const summaryQuery = useQuery({
    queryKey: ["dashboard-summary", { schoolId, branchId }],
    enabled: Boolean(schoolId),
    queryFn: () =>
      apiFetch<DashboardSummary>(`/dashboard/summary${qs({ school_id: schoolId, branch_id: branchId })}`),
  });

  const expenseCategoriesQuery = useQuery({
    queryKey: ["expense-categories", schoolId],
    enabled: Boolean(schoolId),
    queryFn: () =>
      apiFetch<Category[]>(`/expense-categories${qs({ school_id: schoolId })}`),
  });

  const incomeCategoriesQuery = useQuery({
    queryKey: ["income-categories", schoolId],
    enabled: Boolean(schoolId),
    queryFn: () =>
      apiFetch<Category[]>(`/income-categories${qs({ school_id: schoolId })}`),
  });

  const expensesQuery = useQuery({
    queryKey: ["expenses", { schoolId, branchId, expensePage }],
    enabled: Boolean(schoolId) && tab === "expenses",
    queryFn: () =>
      apiFetch<Paginated<Expense>>(
        `/expenses${qs({ school_id: schoolId, branch_id: branchId, page: expensePage, page_size: 20 })}`,
      ),
  });

  const revenueQuery = useQuery({
    queryKey: ["revenue", { schoolId, branchId, revenuePage }],
    enabled: Boolean(schoolId) && tab === "revenue",
    queryFn: () =>
      apiFetch<Paginated<Revenue>>(
        `/revenue${qs({ school_id: schoolId, branch_id: branchId, page: revenuePage, page_size: 20 })}`,
      ),
  });

  const journalQuery = useQuery({
    queryKey: ["journal", schoolId],
    enabled: Boolean(schoolId) && tab === "ledger",
    queryFn: () => apiFetch<JournalEntry[]>(`/journal-entries${qs({ school_id: schoolId })}`),
  });

  const expenseCategoryMap = useMemo(() => {
    const map = new Map<string, string>();
    for (const category of expenseCategoriesQuery.data ?? []) map.set(category.id, category.name);
    return map;
  }, [expenseCategoriesQuery.data]);

  const incomeCategoryMap = useMemo(() => {
    const map = new Map<string, string>();
    for (const category of incomeCategoriesQuery.data ?? []) map.set(category.id, category.name);
    return map;
  }, [incomeCategoriesQuery.data]);

  const createExpense = useMutation({
    mutationFn: () =>
      apiFetch<Expense>("/expenses", {
        method: "POST",
        body: JSON.stringify({
          school_id: schoolId,
          branch_id: branchId,
          category_id: expenseForm.category_id || null,
          amount: Number(expenseForm.amount).toFixed(2),
          expense_date: expenseForm.expense_date,
          vendor: expenseForm.vendor.trim() || null,
          description: expenseForm.description.trim() || null,
          status: expenseForm.status,
          payment_date: expenseForm.status === "paid" ? expenseForm.expense_date : null,
        }),
      }),
    onSuccess: () => {
      toast.success("Expense recorded");
      setExpenseOpen(false);
      setExpenseForm({
        amount: "",
        category_id: "",
        expense_date: todayISO(),
        vendor: "",
        description: "",
        status: "paid",
      });
      void queryClient.invalidateQueries({ queryKey: ["expenses"] });
      void queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] });
      void queryClient.invalidateQueries({ queryKey: ["dashboard-charts"] });
    },
    onError: (err) =>
      setError(err instanceof ApiError ? err.message : "Unable to record expense"),
  });

  const createRevenue = useMutation({
    mutationFn: () =>
      apiFetch<Revenue>("/revenue", {
        method: "POST",
        body: JSON.stringify({
          school_id: schoolId,
          branch_id: branchId,
          category_id: revenueForm.category_id || null,
          amount: Number(revenueForm.amount).toFixed(2),
          entry_date: revenueForm.entry_date,
          source: revenueForm.source.trim() || null,
          description: revenueForm.description.trim() || null,
          status: revenueForm.status,
        }),
      }),
    onSuccess: () => {
      toast.success("Revenue recorded");
      setRevenueOpen(false);
      setRevenueForm({
        amount: "",
        category_id: "",
        entry_date: todayISO(),
        source: "",
        description: "",
        status: "received",
      });
      void queryClient.invalidateQueries({ queryKey: ["revenue"] });
      void queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] });
      void queryClient.invalidateQueries({ queryKey: ["dashboard-charts"] });
    },
    onError: (err) =>
      setError(err instanceof ApiError ? err.message : "Unable to record revenue"),
  });

  const summary = summaryQuery.data;
  const expenses = expensesQuery.data;
  const revenue = revenueQuery.data;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold tracking-tight text-slate-900">Finance</h2>
          <p className="text-sm text-slate-500">
            Track expenses, other income and the double-entry ledger.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button
            variant="secondary"
            onClick={() => {
              setError(null);
              setRevenueOpen(true);
            }}
          >
            <ArrowDownLeft className="h-4 w-4" /> Add revenue
          </Button>
          <Button
            onClick={() => {
              setError(null);
              setExpenseOpen(true);
            }}
          >
            <Plus className="h-4 w-4" /> Add expense
          </Button>
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <Card className="flex items-center gap-3 p-5">
          <span className="flex h-10 w-10 items-center justify-center rounded-2xl bg-rose-50 text-rose-600">
            <Wallet className="h-5 w-5" />
          </span>
          <div>
            <p className="text-xs uppercase tracking-wide text-slate-500">Expenses</p>
            <p className="text-xl font-bold text-slate-900">
              {formatCurrency(summary?.total_expenses ?? 0)}
            </p>
          </div>
        </Card>
        <Card className="flex items-center gap-3 p-5">
          <span className="flex h-10 w-10 items-center justify-center rounded-2xl bg-emerald-50 text-emerald-600">
            <ArrowDownLeft className="h-5 w-5" />
          </span>
          <div>
            <p className="text-xs uppercase tracking-wide text-slate-500">Other revenue</p>
            <p className="text-xl font-bold text-slate-900">
              {formatCurrency(summary?.other_revenue ?? 0)}
            </p>
          </div>
        </Card>
        <Card className="flex items-center gap-3 p-5">
          <span className="flex h-10 w-10 items-center justify-center rounded-2xl bg-brand-50 text-brand-600">
            <Landmark className="h-5 w-5" />
          </span>
          <div>
            <p className="text-xs uppercase tracking-wide text-slate-500">Operating surplus</p>
            <p className="text-xl font-bold text-slate-900">
              {formatCurrency(summary?.operating_surplus ?? 0)}
            </p>
          </div>
        </Card>
      </div>

      <Card>
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 p-3">
          <div className="flex rounded-xl bg-slate-100 p-0.5 text-xs font-semibold">
            {(["expenses", "revenue", "ledger"] as Tab[]).map((value) => (
              <button
                key={value}
                type="button"
                onClick={() => setTab(value)}
                className={
                  tab === value
                    ? "rounded-lg bg-white px-3 py-1.5 text-slate-900 shadow-sm"
                    : "px-3 py-1.5 text-slate-500 hover:text-slate-700"
                }
              >
                {titleCase(value)}
              </button>
            ))}
          </div>
          <p className="text-xs text-slate-500">
            Every payment, expense and revenue posts to the ledger automatically.
          </p>
        </div>

        {tab === "expenses" && (
          <CardContent className="p-0">
            {expensesQuery.isLoading ? (
              <div className="space-y-2 p-4">
                {Array.from({ length: 5 }).map((_, index) => (
                  <Skeleton key={index} className="h-11" />
                ))}
              </div>
            ) : expenses && expenses.items.length > 0 ? (
              <>
                <Table>
                  <THead>
                    <TR>
                      <TH>Description</TH>
                      <TH>Category</TH>
                      <TH>Vendor</TH>
                      <TH>Date</TH>
                      <TH>Amount</TH>
                      <TH>Status</TH>
                    </TR>
                  </THead>
                  <TBody>
                    {expenses.items.map((expense) => (
                      <TR key={expense.id}>
                        <TD className="font-medium text-slate-800">
                          {expense.description ?? "Expense"}
                        </TD>
                        <TD>
                          {expense.category_id
                            ? expenseCategoryMap.get(expense.category_id) ?? "Uncategorised"
                            : "Uncategorised"}
                        </TD>
                        <TD>{expense.vendor ?? "—"}</TD>
                        <TD>{formatDate(expense.expense_date)}</TD>
                        <TD className="font-semibold text-slate-800">
                          {formatCurrency(expense.amount)}
                        </TD>
                        <TD>
                          <Badge tone={expense.status} />
                        </TD>
                      </TR>
                    ))}
                  </TBody>
                </Table>
                <Pagination
                  page={expenses.page}
                  pages={expenses.pages}
                  total={expenses.total}
                  onPage={setExpensePage}
                />
              </>
            ) : (
              <EmptyState
                icon={Wallet}
                title="No expenses recorded"
                description="Track salaries, utilities and maintenance here."
                action={
                  <Button size="sm" onClick={() => setExpenseOpen(true)}>
                    <Plus className="h-4 w-4" /> Add expense
                  </Button>
                }
              />
            )}
          </CardContent>
        )}

        {tab === "revenue" && (
          <CardContent className="p-0">
            {revenueQuery.isLoading ? (
              <div className="space-y-2 p-4">
                {Array.from({ length: 5 }).map((_, index) => (
                  <Skeleton key={index} className="h-11" />
                ))}
              </div>
            ) : revenue && revenue.items.length > 0 ? (
              <>
                <Table>
                  <THead>
                    <TR>
                      <TH>Description</TH>
                      <TH>Category</TH>
                      <TH>Source</TH>
                      <TH>Date</TH>
                      <TH>Amount</TH>
                      <TH>Status</TH>
                    </TR>
                  </THead>
                  <TBody>
                    {revenue.items.map((entry) => (
                      <TR key={entry.id}>
                        <TD className="font-medium text-slate-800">
                          {entry.description ?? "Revenue"}
                        </TD>
                        <TD>
                          {entry.category_id
                            ? incomeCategoryMap.get(entry.category_id) ?? "Uncategorised"
                            : "Uncategorised"}
                        </TD>
                        <TD>{entry.source ?? "—"}</TD>
                        <TD>{formatDate(entry.entry_date)}</TD>
                        <TD className="font-semibold text-slate-800">
                          {formatCurrency(entry.amount)}
                        </TD>
                        <TD>
                          <Badge tone={entry.status} />
                        </TD>
                      </TR>
                    ))}
                  </TBody>
                </Table>
                <Pagination
                  page={revenue.page}
                  pages={revenue.pages}
                  total={revenue.total}
                  onPage={setRevenuePage}
                />
              </>
            ) : (
              <EmptyState
                icon={ArrowDownLeft}
                title="No other revenue"
                description="Record donations, rentals or grants here."
                action={
                  <Button size="sm" onClick={() => setRevenueOpen(true)}>
                    <ArrowDownLeft className="h-4 w-4" /> Add revenue
                  </Button>
                }
              />
            )}
          </CardContent>
        )}

        {tab === "ledger" && (
          <CardContent className="p-0">
            {journalQuery.isLoading ? (
              <div className="space-y-2 p-4">
                {Array.from({ length: 5 }).map((_, index) => (
                  <Skeleton key={index} className="h-11" />
                ))}
              </div>
            ) : journalQuery.data && journalQuery.data.length > 0 ? (
              <Table>
                <THead>
                  <TR>
                    <TH>Date</TH>
                    <TH>Description</TH>
                    <TH>Source</TH>
                    <TH>Debit</TH>
                    <TH>Credit</TH>
                    <TH className="text-right">Lines</TH>
                  </TR>
                </THead>
                <TBody>
                  {journalQuery.data.map((entry) => (
                    <TR key={entry.id}>
                      <TD>{formatDate(entry.entry_date)}</TD>
                      <TD className="font-medium text-slate-800">{entry.description}</TD>
                      <TD>
                        <Badge tone="active" dot={false}>
                          {titleCase(entry.source_type ?? "manual")}
                        </Badge>
                      </TD>
                      <TD>{formatCurrency(entry.total_debit)}</TD>
                      <TD>{formatCurrency(entry.total_credit)}</TD>
                      <TD className="text-right">
                        <Button variant="ghost" size="sm" onClick={() => setJournalDetail(entry)}>
                          <BookOpen className="h-3.5 w-3.5" /> View
                        </Button>
                      </TD>
                    </TR>
                  ))}
                </TBody>
              </Table>
            ) : (
              <EmptyState
                icon={BookOpen}
                title="Ledger is empty"
                description="Entries appear as payments and expenses are posted."
              />
            )}
          </CardContent>
        )}
      </Card>

      <Dialog
        open={expenseOpen}
        onOpenChange={(value) => {
          setExpenseOpen(value);
          setError(null);
        }}
        title="Add expense"
        description="Record an outgoing payment against a category."
      >
        <form
          className="space-y-4"
          onSubmit={(event) => {
            event.preventDefault();
            setError(null);
            createExpense.mutate();
          }}
        >
          {error && (
            <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
              {error}
            </div>
          )}
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label htmlFor="expense_amount">Amount</Label>
              <Input
                id="expense_amount"
                type="number"
                min="0"
                step="0.01"
                required
                value={expenseForm.amount}
                onChange={(event) =>
                  setExpenseForm((current) => ({ ...current, amount: event.target.value }))
                }
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="expense_category">Category</Label>
              <Select
                id="expense_category"
                value={expenseForm.category_id}
                onChange={(event) =>
                  setExpenseForm((current) => ({ ...current, category_id: event.target.value }))
                }
              >
                <option value="">Uncategorised</option>
                {(expenseCategoriesQuery.data ?? []).map((category) => (
                  <option key={category.id} value={category.id}>
                    {category.name}
                  </option>
                ))}
              </Select>
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="expense_date">Date</Label>
              <Input
                id="expense_date"
                type="date"
                required
                value={expenseForm.expense_date}
                onChange={(event) =>
                  setExpenseForm((current) => ({ ...current, expense_date: event.target.value }))
                }
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="expense_status">Status</Label>
              <Select
                id="expense_status"
                value={expenseForm.status}
                onChange={(event) =>
                  setExpenseForm((current) => ({ ...current, status: event.target.value }))
                }
              >
                <option value="paid">Paid</option>
                <option value="pending">Pending</option>
                <option value="cancelled">Cancelled</option>
              </Select>
            </div>
            <div className="space-y-1.5 sm:col-span-2">
              <Label htmlFor="expense_vendor">Vendor</Label>
              <Input
                id="expense_vendor"
                placeholder="Vendor or payee"
                value={expenseForm.vendor}
                onChange={(event) =>
                  setExpenseForm((current) => ({ ...current, vendor: event.target.value }))
                }
              />
            </div>
            <div className="space-y-1.5 sm:col-span-2">
              <Label htmlFor="expense_description">Description</Label>
              <Textarea
                id="expense_description"
                rows={2}
                placeholder="What was this for?"
                value={expenseForm.description}
                onChange={(event) =>
                  setExpenseForm((current) => ({ ...current, description: event.target.value }))
                }
              />
            </div>
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setExpenseOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={createExpense.isPending}>
              {createExpense.isPending ? "Saving…" : "Add expense"}
            </Button>
          </div>
        </form>
      </Dialog>

      <Dialog
        open={revenueOpen}
        onOpenChange={(value) => {
          setRevenueOpen(value);
          setError(null);
        }}
        title="Add revenue"
        description="Record non-fee income such as grants or rentals."
      >
        <form
          className="space-y-4"
          onSubmit={(event) => {
            event.preventDefault();
            setError(null);
            createRevenue.mutate();
          }}
        >
          {error && (
            <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
              {error}
            </div>
          )}
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label htmlFor="revenue_amount">Amount</Label>
              <Input
                id="revenue_amount"
                type="number"
                min="0"
                step="0.01"
                required
                value={revenueForm.amount}
                onChange={(event) =>
                  setRevenueForm((current) => ({ ...current, amount: event.target.value }))
                }
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="revenue_category">Category</Label>
              <Select
                id="revenue_category"
                value={revenueForm.category_id}
                onChange={(event) =>
                  setRevenueForm((current) => ({ ...current, category_id: event.target.value }))
                }
              >
                <option value="">Uncategorised</option>
                {(incomeCategoriesQuery.data ?? []).map((category) => (
                  <option key={category.id} value={category.id}>
                    {category.name}
                  </option>
                ))}
              </Select>
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="revenue_date">Date</Label>
              <Input
                id="revenue_date"
                type="date"
                required
                value={revenueForm.entry_date}
                onChange={(event) =>
                  setRevenueForm((current) => ({ ...current, entry_date: event.target.value }))
                }
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="revenue_status">Status</Label>
              <Select
                id="revenue_status"
                value={revenueForm.status}
                onChange={(event) =>
                  setRevenueForm((current) => ({ ...current, status: event.target.value }))
                }
              >
                <option value="received">Received</option>
                <option value="pending">Pending</option>
              </Select>
            </div>
            <div className="space-y-1.5 sm:col-span-2">
              <Label htmlFor="revenue_source">Source</Label>
              <Input
                id="revenue_source"
                placeholder="Donor, tenant, grant"
                value={revenueForm.source}
                onChange={(event) =>
                  setRevenueForm((current) => ({ ...current, source: event.target.value }))
                }
              />
            </div>
            <div className="space-y-1.5 sm:col-span-2">
              <Label htmlFor="revenue_description">Description</Label>
              <Textarea
                id="revenue_description"
                rows={2}
                value={revenueForm.description}
                onChange={(event) =>
                  setRevenueForm((current) => ({ ...current, description: event.target.value }))
                }
              />
            </div>
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setRevenueOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={createRevenue.isPending}>
              {createRevenue.isPending ? "Saving…" : "Add revenue"}
            </Button>
          </div>
        </form>
      </Dialog>

      <Dialog
        open={Boolean(journalDetail)}
        onOpenChange={(value) => !value && setJournalDetail(null)}
        title="Journal entry"
        description={journalDetail?.description}
        className="max-w-2xl"
      >
        {journalDetail && (
          <div className="space-y-4">
            <div className="flex flex-wrap gap-2 text-xs text-slate-500">
              <span>{formatDate(journalDetail.entry_date)}</span>
              <span>·</span>
              <span>{titleCase(journalDetail.source_type ?? "manual")}</span>
              {journalDetail.reference && <span>· {journalDetail.reference}</span>}
            </div>
            <Table>
              <THead>
                <TR>
                  <TH>Account</TH>
                  <TH className="text-right">Debit</TH>
                  <TH className="text-right">Credit</TH>
                </TR>
              </THead>
              <TBody>
                {journalDetail.lines.map((line, index) => (
                  <TR key={index}>
                    <TD className="font-medium text-slate-800">{line.account_name}</TD>
                    <TD className="text-right">
                      {Number(line.debit) > 0 ? formatCurrency(line.debit) : "—"}
                    </TD>
                    <TD className="text-right">
                      {Number(line.credit) > 0 ? formatCurrency(line.credit) : "—"}
                    </TD>
                  </TR>
                ))}
              </TBody>
            </Table>
            <div className="flex justify-between rounded-xl bg-slate-50 px-4 py-3 text-sm font-semibold">
              <span>Total</span>
              <span>
                {formatCurrency(journalDetail.total_debit)} /{" "}
                {formatCurrency(journalDetail.total_credit)}
              </span>
            </div>
          </div>
        )}
      </Dialog>

      <p className="flex items-center gap-1.5 text-xs text-slate-400">
        <ArrowUpRight className="h-3.5 w-3.5" /> Every collection is booked against fee income
        receivable automatically.
      </p>
    </div>
  );
}
