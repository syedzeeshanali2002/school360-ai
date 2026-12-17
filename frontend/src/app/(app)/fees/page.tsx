"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  BookOpenCheck,
  Copy,
  Layers,
  Plus,
  ReceiptText,
  Trash2,
} from "lucide-react";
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
import type { FeeComponent, FeeStructure } from "@/lib/types";
import { formatCurrency, qs, titleCase } from "@/lib/utils";

const scheduleConfig: Record<string, { label: string; count: number; interval: number }> = {
  annual: { label: "Annual", count: 1, interval: 0 },
  half_yearly: { label: "Half yearly", count: 2, interval: 6 },
  quarterly: { label: "Quarterly", count: 4, interval: 3 },
  term: { label: "Term", count: 3, interval: 4 },
  monthly: { label: "Monthly", count: 12, interval: 1 },
  custom: { label: "Custom (3 parts)", count: 3, interval: 3 },
};

function addMonths(base: Date, months: number) {
  const date = new Date(base);
  date.setMonth(date.getMonth() + months);
  return date.toISOString().slice(0, 10);
}

function splitAmount(total: number, count: number) {
  const totalPaise = Math.round(total * 100);
  const base = Math.floor(totalPaise / count);
  const amounts = Array.from({ length: count }, () => base / 100);
  amounts[count - 1] = (totalPaise - base * (count - 1)) / 100;
  return amounts;
}

interface ItemRow {
  component_id: string;
  amount: string;
}

export default function FeesPage() {
  const { schoolId, branchId, academicYearId, classes } = useWorkspace();
  const queryClient = useQueryClient();
  const [structureOpen, setStructureOpen] = useState(false);
  const [componentOpen, setComponentOpen] = useState(false);
  const [showInactive, setShowInactive] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [structureForm, setStructureForm] = useState({
    name: "",
    class_id: "",
    schedule: "term",
    category: "",
  });
  const [items, setItems] = useState<ItemRow[]>([{ component_id: "", amount: "" }]);
  const [componentForm, setComponentForm] = useState({ name: "", code: "" });

  const componentsQuery = useQuery({
    queryKey: ["fee-components", schoolId],
    enabled: Boolean(schoolId),
    queryFn: () => apiFetch<FeeComponent[]>(`/fee-components${qs({ school_id: schoolId })}`),
  });

  const structuresQuery = useQuery({
    queryKey: ["fee-structures", schoolId, branchId, academicYearId, showInactive],
    enabled: Boolean(schoolId),
    queryFn: () =>
      apiFetch<FeeStructure[]>(
        `/fee-structures${qs({
          school_id: schoolId,
          branch_id: branchId,
          academic_year_id: academicYearId,
          is_active: showInactive ? undefined : true,
        })}`,
      ),
  });

  function openFromTemplate(structure: FeeStructure) {
    setError(null);
    setStructureForm({
      name: `${structure.name} copy`,
      class_id: structure.class_id ?? "",
      schedule: structure.payment_schedule in scheduleConfig ? structure.payment_schedule : "term",
      category: structure.student_category ?? "",
    });
    setItems(
      structure.items.length > 0
        ? structure.items.map((item) => ({ component_id: item.fee_component_id, amount: item.amount }))
        : [{ component_id: "", amount: "" }],
    );
    setStructureOpen(true);
  }

  const classMap = useMemo(() => {
    const map = new Map<string, string>();
    for (const item of classes) {
      map.set(item.id, `${item.name}${item.section ? ` · ${item.section}` : ""}`);
    }
    return map;
  }, [classes]);

  const components = useMemo(() => componentsQuery.data ?? [], [componentsQuery.data]);
  const componentMap = useMemo(() => {
    const map = new Map<string, FeeComponent>();
    for (const component of components) map.set(component.id, component);
    return map;
  }, [components]);

  const createComponent = useMutation({
    mutationFn: () =>
      apiFetch<FeeComponent>("/fee-components", {
        method: "POST",
        body: JSON.stringify({
          school_id: schoolId,
          name: componentForm.name.trim(),
          code: componentForm.code.trim().toUpperCase(),
          is_recurring: false,
        }),
      }),
    onSuccess: () => {
      toast.success("Fee component created");
      setComponentForm({ name: "", code: "" });
      setComponentOpen(false);
      void queryClient.invalidateQueries({ queryKey: ["fee-components"] });
    },
    onError: (err) =>
      setError(err instanceof ApiError ? err.message : "Unable to create component"),
  });

  const createStructure = useMutation({
    mutationFn: () => {
      const config = scheduleConfig[structureForm.schedule] ?? scheduleConfig.term;
      const total = items.reduce((sum, item) => sum + Number(item.amount || 0), 0);
      if (!structureForm.name.trim() || items.length === 0 || total <= 0) {
        throw new ApiError("Add a name and at least one priced component", 422);
      }
      if (items.some((item) => !item.component_id || Number(item.amount) <= 0)) {
        throw new ApiError("Every line needs a component and a positive amount", 422);
      }
      const amounts = splitAmount(total, config.count);
      const today = new Date();
      return apiFetch<FeeStructure>("/fee-structures", {
        method: "POST",
        body: JSON.stringify({
          school_id: schoolId,
          branch_id: branchId,
          academic_year_id: academicYearId,
          class_id: structureForm.class_id || null,
          name: structureForm.name.trim(),
          student_category: structureForm.category.trim() || null,
          payment_schedule: structureForm.schedule,
          items: items.map((item) => ({
            fee_component_id: item.component_id,
            amount: Number(item.amount).toFixed(2),
            is_optional: false,
          })),
          installments: amounts.map((amount, index) => ({
            sequence: index + 1,
            name: `${config.label} ${index + 1}`,
            due_date: addMonths(today, index * config.interval),
            amount: amount.toFixed(2),
          })),
        }),
      });
    },
    onSuccess: () => {
      toast.success("Fee structure created");
      setStructureOpen(false);
      setStructureForm({ name: "", class_id: "", schedule: "term", category: "" });
      setItems([{ component_id: "", amount: "" }]);
      void queryClient.invalidateQueries({ queryKey: ["fee-structures"] });
    },
    onError: (err) =>
      setError(err instanceof ApiError ? err.message : "Unable to create fee structure"),
  });

  const deactivate = useMutation({
    mutationFn: (id: string) =>
      apiFetch(`/fee-structures/${id}/deactivate`, { method: "PATCH" }),
    onSuccess: () => {
      toast.success("Fee structure deactivated");
      void queryClient.invalidateQueries({ queryKey: ["fee-structures"] });
    },
    onError: (err) =>
      toast.error(err instanceof ApiError ? err.message : "Unable to deactivate"),
  });

  const structures = structuresQuery.data ?? [];
  const estimatedTotal = items.reduce((sum, item) => sum + Number(item.amount || 0), 0);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold tracking-tight text-slate-900">Fee structures</h2>
          <p className="text-sm text-slate-500">
            Build reusable fee plans and generate installment schedules.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="secondary" onClick={() => { setError(null); setComponentOpen(true); }}>
            <Plus className="h-4 w-4" /> Fee component
          </Button>
          <Button
            onClick={() => {
              setError(null);
              if (components.length === 0) {
                setComponentOpen(true);
                return;
              }
              setStructureOpen(true);
            }}
          >
            <ReceiptText className="h-4 w-4" /> New structure
          </Button>
        </div>
      </div>

      <Card>
        <CardHeader className="flex-row items-center justify-between pb-3">
          <div>
            <CardTitle className="flex items-center gap-2">
              <Layers className="h-4 w-4 text-brand-600" /> Fee components
            </CardTitle>
            <CardDescription>Tuition, transport, labs and more</CardDescription>
          </div>
        </CardHeader>
        <CardContent className="flex flex-wrap gap-2 pt-0">
          {componentsQuery.isLoading ? (
            <Skeleton className="h-8 w-48" />
          ) : components.length > 0 ? (
            components.map((component) => (
              <span
                key={component.id}
                className="inline-flex items-center gap-2 rounded-full border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700"
              >
                {component.name}
                <span className="text-slate-400">{component.code}</span>
              </span>
            ))
          ) : (
            <p className="text-sm text-slate-500">
              No components yet. Create your first fee head to build a structure.
            </p>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="flex-row flex-wrap items-center justify-between gap-3 pb-3">
          <div>
            <CardTitle>Structures</CardTitle>
            <CardDescription>Active plans for the selected academic year</CardDescription>
          </div>
          <label className="flex items-center gap-2 text-xs font-medium text-slate-600">
            <input
              type="checkbox"
              checked={showInactive}
              onChange={(event) => setShowInactive(event.target.checked)}
              className="h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
            />
            Show inactive
          </label>
        </CardHeader>
        <CardContent className="p-0">
          {structuresQuery.isLoading ? (
            <div className="space-y-2 p-4">
              {Array.from({ length: 4 }).map((_, index) => (
                <Skeleton key={index} className="h-12" />
              ))}
            </div>
          ) : structures.length > 0 ? (
            <Table>
              <THead>
                <TR>
                  <TH>Structure</TH>
                  <TH>Class</TH>
                  <TH>Schedule</TH>
                  <TH>Total</TH>
                  <TH>Installments</TH>
                  <TH>Status</TH>
                  <TH className="text-right">Actions</TH>
                </TR>
              </THead>
              <TBody>
                {structures.map((structure) => (
                  <TR key={structure.id}>
                    <TD>
                      <p className="font-semibold text-slate-800">{structure.name}</p>
                      <p className="text-xs text-slate-400">
                        {structure.items.length} components
                        {structure.student_category ? ` · ${structure.student_category}` : ""}
                      </p>
                    </TD>
                    <TD>
                      {structure.class_id ? classMap.get(structure.class_id) ?? "—" : "All classes"}
                    </TD>
                    <TD>{scheduleConfig[structure.payment_schedule]?.label ?? titleCase(structure.payment_schedule)}</TD>
                    <TD className="font-semibold text-slate-800">
                      {formatCurrency(structure.total_amount)}
                    </TD>
                    <TD>{structure.installments.length}</TD>
                    <TD>
                      <Badge tone={structure.is_active ? "active" : "inactive"} />
                    </TD>
                    <TD className="text-right">
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => openFromTemplate(structure)}
                      >
                        <Copy className="h-3.5 w-3.5" /> Copy
                      </Button>
                      {structure.is_active && (
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => {
                            if (confirm(`Deactivate "${structure.name}"?`)) {
                              deactivate.mutate(structure.id);
                            }
                          }}
                        >
                          <Trash2 className="h-3.5 w-3.5" /> Deactivate
                        </Button>
                      )}
                    </TD>
                  </TR>
                ))}
              </TBody>
            </Table>
          ) : (
            <EmptyState
              icon={BookOpenCheck}
              title="No fee structures yet"
              description="Create a structure with components and installments to start assigning fees."
              action={
                <Button size="sm" onClick={() => setStructureOpen(true)}>
                  <Plus className="h-4 w-4" /> New structure
                </Button>
              }
            />
          )}
        </CardContent>
      </Card>

      <Dialog
        open={componentOpen}
        onOpenChange={(value) => { setComponentOpen(value); setError(null); }}
        title="New fee component"
        description="A reusable fee head such as tuition or transport."
      >
        <form
          className="space-y-4"
          onSubmit={(event) => {
            event.preventDefault();
            setError(null);
            createComponent.mutate();
          }}
        >
          {error && (
            <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
              {error}
            </div>
          )}
          <div className="space-y-1.5">
            <Label htmlFor="component_name">Name</Label>
            <Input
              id="component_name"
              required
              placeholder="Tuition fee"
              value={componentForm.name}
              onChange={(event) => setComponentForm((c) => ({ ...c, name: event.target.value }))}
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="component_code">Code</Label>
            <Input
              id="component_code"
              required
              placeholder="TUITION"
              value={componentForm.code}
              onChange={(event) => setComponentForm((c) => ({ ...c, code: event.target.value }))}
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setComponentOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={createComponent.isPending}>
              {createComponent.isPending ? "Creating…" : "Create component"}
            </Button>
          </div>
        </form>
      </Dialog>

      <Dialog
        open={structureOpen}
        onOpenChange={(value) => { setStructureOpen(value); setError(null); }}
        title="New fee structure"
        description="Pick components, set amounts and we will generate the schedule."
        className="max-w-2xl"
      >
        <form
          className="space-y-5"
          onSubmit={(event) => {
            event.preventDefault();
            setError(null);
            createStructure.mutate();
          }}
        >
          {error && (
            <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
              {error}
            </div>
          )}
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5 sm:col-span-2">
              <Label htmlFor="structure_name">Structure name</Label>
              <Input
                id="structure_name"
                required
                placeholder="Class 5 · 2026-27"
                value={structureForm.name}
                onChange={(event) =>
                  setStructureForm((current) => ({ ...current, name: event.target.value }))
                }
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="structure_class">Class</Label>
              <Select
                id="structure_class"
                value={structureForm.class_id}
                onChange={(event) =>
                  setStructureForm((current) => ({ ...current, class_id: event.target.value }))
                }
              >
                <option value="">All classes</option>
                {classes.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.name}
                    {item.section ? ` · ${item.section}` : ""}
                  </option>
                ))}
              </Select>
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="schedule">Payment schedule</Label>
              <Select
                id="schedule"
                value={structureForm.schedule}
                onChange={(event) =>
                  setStructureForm((current) => ({ ...current, schedule: event.target.value }))
                }
              >
                {Object.entries(scheduleConfig).map(([value, config]) => (
                  <option key={value} value={value}>
                    {config.label} ({config.count} installment{config.count > 1 ? "s" : ""})
                  </option>
                ))}
              </Select>
            </div>
            <div className="space-y-1.5 sm:col-span-2">
              <Label htmlFor="category">Student category (optional)</Label>
              <Input
                id="category"
                placeholder="General / scholarship"
                value={structureForm.category}
                onChange={(event) =>
                  setStructureForm((current) => ({ ...current, category: event.target.value }))
                }
              />
            </div>
          </div>

          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <p className="text-sm font-semibold text-slate-800">Components</p>
              <span className="text-xs text-slate-500">
                Total {formatCurrency(estimatedTotal)}
              </span>
            </div>
            {items.map((item, index) => (
              <div key={index} className="flex items-end gap-2">
                <div className="flex-1 space-y-1.5">
                  <Label className="text-xs text-slate-500">Component</Label>
                  <Select
                    value={item.component_id}
                    onChange={(event) =>
                      setItems((current) =>
                        current.map((row, rowIndex) =>
                          rowIndex === index ? { ...row, component_id: event.target.value } : row,
                        ),
                      )
                    }
                  >
                    <option value="">Select component</option>
                    {components.map((component) => (
                      <option key={component.id} value={component.id}>
                        {component.name}
                      </option>
                    ))}
                  </Select>
                </div>
                <div className="w-32 space-y-1.5">
                  <Label className="text-xs text-slate-500">Amount</Label>
                  <Input
                    type="number"
                    min="0"
                    step="0.01"
                    value={item.amount}
                    onChange={(event) =>
                      setItems((current) =>
                        current.map((row, rowIndex) =>
                          rowIndex === index ? { ...row, amount: event.target.value } : row,
                        ),
                      )
                    }
                  />
                </div>
                <Button
                  type="button"
                  variant="ghost"
                  size="icon"
                  disabled={items.length === 1}
                  onClick={() => setItems((current) => current.filter((_, i) => i !== index))}
                >
                  <Trash2 className="h-4 w-4" />
                </Button>
              </div>
            ))}
            <Button
              type="button"
              variant="secondary"
              size="sm"
              onClick={() => setItems((current) => [...current, { component_id: "", amount: "" }])}
            >
              <Plus className="h-3.5 w-3.5" /> Add component line
            </Button>
          </div>

          <div className="rounded-xl bg-slate-50 p-3 text-xs text-slate-500">
            Installments are split evenly across{" "}
            {scheduleConfig[structureForm.schedule]?.count ?? 3} due dates starting today.
            {items.some((item) => item.component_id) &&
              ` Reusing ${componentMap.get(items[0].component_id)?.name ?? "a component"} is fine across structures.`}
          </div>

          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setStructureOpen(false)}>
              Cancel
            </Button>
            <Button
              type="submit"
              disabled={createStructure.isPending || components.length === 0}
            >
              {createStructure.isPending ? "Creating…" : "Create structure"}
            </Button>
          </div>
        </form>
      </Dialog>
    </div>
  );
}
