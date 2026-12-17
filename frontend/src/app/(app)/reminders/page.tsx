"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  BellRing,
  CheckCircle2,
  MessageCircle,
  Play,
  Plus,
  Send,
} from "lucide-react";
import { useState } from "react";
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
  NotificationLog,
  Paginated,
  ReminderRule,
  WhatsAppTemplate,
} from "@/lib/types";
import { formatDateTime, qs, titleCase } from "@/lib/utils";

type Tab = "rules" | "templates" | "logs";

interface DispatchResult {
  queued: number;
  skipped: number;
  details: Array<Record<string, unknown>>;
}

export default function RemindersPage() {
  const { schoolId } = useWorkspace();
  const queryClient = useQueryClient();
  const [tab, setTab] = useState<Tab>("rules");
  const [logPage, setLogPage] = useState(1);
  const [logStatus, setLogStatus] = useState("");
  const [ruleOpen, setRuleOpen] = useState(false);
  const [templateOpen, setTemplateOpen] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [ruleForm, setRuleForm] = useState({
    name: "",
    reminder_type: "pre_due",
    timing_days: "3",
    send_time: "09:00",
    channel: "whatsapp",
    template_id: "",
  });
  const [templateForm, setTemplateForm] = useState({
    name: "",
    meta_template_name: "",
    language: "en",
    category: "UTILITY",
    body: "",
    variables: "",
  });

  const rulesQuery = useQuery({
    queryKey: ["reminder-rules", schoolId],
    enabled: Boolean(schoolId),
    queryFn: () => apiFetch<ReminderRule[]>(`/reminders/rules${qs({ school_id: schoolId })}`),
  });

  const templatesQuery = useQuery({
    queryKey: ["reminder-templates", schoolId],
    enabled: Boolean(schoolId),
    queryFn: () => apiFetch<WhatsAppTemplate[]>(`/reminders/templates${qs({ school_id: schoolId })}`),
  });

  const logsQuery = useQuery({
    queryKey: ["reminder-logs", schoolId, logPage, logStatus],
    enabled: Boolean(schoolId) && tab === "logs",
    queryFn: () =>
      apiFetch<Paginated<NotificationLog>>(
        `/reminders/logs${qs({
          school_id: schoolId,
          page: logPage,
          page_size: 25,
          status: logStatus || undefined,
        })}`,
      ),
  });

  const toggleRule = useMutation({
    mutationFn: (rule: ReminderRule) =>
      apiFetch(`/reminders/rules/${rule.id}`, {
        method: "PATCH",
        body: JSON.stringify({ is_active: !rule.is_active }),
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["reminder-rules"] });
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Unable to update rule"),
  });

  const createRule = useMutation({
    mutationFn: () =>
      apiFetch<ReminderRule>("/reminders/rules", {
        method: "POST",
        body: JSON.stringify({
          school_id: schoolId,
          name: ruleForm.name.trim(),
          reminder_type: ruleForm.reminder_type,
          timing_days: Number(ruleForm.timing_days),
          send_time: ruleForm.send_time.length === 5 ? `${ruleForm.send_time}:00` : ruleForm.send_time,
          channel: ruleForm.channel,
          template_id: ruleForm.template_id || null,
          is_active: true,
        }),
      }),
    onSuccess: () => {
      toast.success("Reminder rule created");
      setRuleOpen(false);
      setRuleForm({
        name: "",
        reminder_type: "pre_due",
        timing_days: "3",
        send_time: "09:00",
        channel: "whatsapp",
        template_id: "",
      });
      void queryClient.invalidateQueries({ queryKey: ["reminder-rules"] });
    },
    onError: (err) =>
      setError(err instanceof ApiError ? err.message : "Unable to create rule"),
  });

  const createTemplate = useMutation({
    mutationFn: () =>
      apiFetch<WhatsAppTemplate>("/reminders/templates", {
        method: "POST",
        body: JSON.stringify({
          school_id: schoolId,
          name: templateForm.name.trim(),
          meta_template_name: templateForm.meta_template_name.trim(),
          language: templateForm.language,
          category: templateForm.category,
          body: templateForm.body.trim(),
          variables: templateForm.variables
            .split(",")
            .map((value) => value.trim())
            .filter(Boolean),
        }),
      }),
    onSuccess: () => {
      toast.success("Template saved as draft");
      setTemplateOpen(false);
      setTemplateForm({
        name: "",
        meta_template_name: "",
        language: "en",
        category: "UTILITY",
        body: "",
        variables: "",
      });
      void queryClient.invalidateQueries({ queryKey: ["reminder-templates"] });
    },
    onError: (err) =>
      setError(err instanceof ApiError ? err.message : "Unable to save template"),
  });

  const dispatchMutation = useMutation({
    mutationFn: () =>
      apiFetch<DispatchResult>(`/reminders/dispatch${qs({ school_id: schoolId })}`, {
        method: "POST",
      }),
    onSuccess: (result) => {
      toast.success(`Queued ${result.queued} reminders · skipped ${result.skipped}`);
      void queryClient.invalidateQueries({ queryKey: ["reminder-logs"] });
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Dispatch failed"),
  });

  const rules = rulesQuery.data ?? [];
  const templates = templatesQuery.data ?? [];
  const activeRules = rules.filter((rule) => rule.is_active).length;
  const logs = logsQuery.data;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold tracking-tight text-slate-900">Reminders</h2>
          <p className="text-sm text-slate-500">
            Automated WhatsApp nudges before and after due dates.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button
            variant="secondary"
            onClick={() => {
              setError(null);
              setTemplateOpen(true);
            }}
          >
            <MessageCircle className="h-4 w-4" /> Template
          </Button>
          <Button onClick={() => void dispatchMutation.mutate()} disabled={dispatchMutation.isPending}>
            <Play className="h-4 w-4" />
            {dispatchMutation.isPending ? "Dispatching…" : "Run now"}
          </Button>
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <Card className="flex items-center gap-3 p-5">
          <span className="flex h-10 w-10 items-center justify-center rounded-2xl bg-brand-50 text-brand-600">
            <BellRing className="h-5 w-5" />
          </span>
          <div>
            <p className="text-xs uppercase tracking-wide text-slate-500">Active rules</p>
            <p className="text-xl font-bold text-slate-900">
              {activeRules} <span className="text-sm font-normal text-slate-400">/ {rules.length}</span>
            </p>
          </div>
        </Card>
        <Card className="flex items-center gap-3 p-5">
          <span className="flex h-10 w-10 items-center justify-center rounded-2xl bg-emerald-50 text-emerald-600">
            <MessageCircle className="h-5 w-5" />
          </span>
          <div>
            <p className="text-xs uppercase tracking-wide text-slate-500">Templates</p>
            <p className="text-xl font-bold text-slate-900">{templates.length}</p>
          </div>
        </Card>
        <Card className="flex items-center gap-3 p-5">
          <span className="flex h-10 w-10 items-center justify-center rounded-2xl bg-amber-50 text-amber-600">
            <Send className="h-5 w-5" />
          </span>
          <div>
            <p className="text-xs uppercase tracking-wide text-slate-500">Provider</p>
            <p className="text-xl font-bold text-slate-900">WhatsApp</p>
          </div>
        </Card>
      </div>

      <Card>
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 p-3">
          <div className="flex rounded-xl bg-slate-100 p-0.5 text-xs font-semibold">
            {(["rules", "templates", "logs"] as Tab[]).map((value) => (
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
          {tab === "rules" && (
            <Button size="sm" onClick={() => { setError(null); setRuleOpen(true); }}>
              <Plus className="h-3.5 w-3.5" /> New rule
            </Button>
          )}
        </div>

        {tab === "rules" && (
          <CardContent className="p-0">
            {rulesQuery.isLoading ? (
              <div className="space-y-2 p-4">
                {Array.from({ length: 4 }).map((_, index) => (
                  <Skeleton key={index} className="h-11" />
                ))}
              </div>
            ) : rules.length > 0 ? (
              <Table>
                <THead>
                  <TR>
                    <TH>Rule</TH>
                    <TH>Type</TH>
                    <TH>Timing</TH>
                    <TH>Send at</TH>
                    <TH>Channel</TH>
                    <TH>Template</TH>
                    <TH>Active</TH>
                  </TR>
                </THead>
                <TBody>
                  {rules.map((rule) => (
                    <TR key={rule.id}>
                      <TD className="font-medium text-slate-800">{rule.name}</TD>
                      <TD>{titleCase(rule.reminder_type)}</TD>
                      <TD>
                        {rule.timing_days === 0
                          ? "On due date"
                          : rule.timing_days > 0
                            ? `${rule.timing_days} days before`
                            : `${Math.abs(rule.timing_days)} days after`}
                      </TD>
                      <TD>{rule.send_time.slice(0, 5)}</TD>
                      <TD>{titleCase(rule.channel)}</TD>
                      <TD>
                        {templates.find((template) => template.id === rule.template_id)?.name ?? "Default"}
                      </TD>
                      <TD>
                        <button
                          type="button"
                          onClick={() => toggleRule.mutate(rule)}
                          className={`relative inline-flex h-5 w-9 items-center rounded-full transition ${
                            rule.is_active ? "bg-brand-600" : "bg-slate-300"
                          }`}
                          aria-label={rule.is_active ? "Deactivate rule" : "Activate rule"}
                        >
                          <span
                            className={`inline-block h-3.5 w-3.5 transform rounded-full bg-white transition ${
                              rule.is_active ? "translate-x-[18px]" : "translate-x-1"
                            }`}
                          />
                        </button>
                      </TD>
                    </TR>
                  ))}
                </TBody>
              </Table>
            ) : (
              <EmptyState
                icon={BellRing}
                title="No reminder rules"
                description="Create a pre-due and overdue rule to automate follow-ups."
                action={
                  <Button size="sm" onClick={() => setRuleOpen(true)}>
                    <Plus className="h-4 w-4" /> New rule
                  </Button>
                }
              />
            )}
          </CardContent>
        )}

        {tab === "templates" && (
          <CardContent className="p-0">
            {templatesQuery.isLoading ? (
              <div className="space-y-2 p-4">
                {Array.from({ length: 3 }).map((_, index) => (
                  <Skeleton key={index} className="h-16" />
                ))}
              </div>
            ) : templates.length > 0 ? (
              <div className="divide-y divide-slate-100">
                {templates.map((template) => (
                  <div key={template.id} className="flex flex-wrap items-start justify-between gap-3 p-4">
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <p className="font-semibold text-slate-800">{template.name}</p>
                        <Badge tone={template.status === "approved" ? "approved" : "pending"} />
                        <span className="text-xs text-slate-400">{template.language}</span>
                      </div>
                      <p className="mt-1 text-sm text-slate-600">{template.body}</p>
                      <p className="mt-1 text-xs text-slate-400">
                        Meta name: {template.meta_template_name}
                        {template.variables.length > 0
                          ? ` · vars: ${template.variables.join(", ")}`
                          : ""}
                      </p>
                    </div>
                    <Badge tone="active" dot={false}>
                      {template.category}
                    </Badge>
                  </div>
                ))}
              </div>
            ) : (
              <EmptyState
                icon={MessageCircle}
                title="No templates yet"
                description="Create a WhatsApp template to personalise reminders."
                action={
                  <Button size="sm" onClick={() => setTemplateOpen(true)}>
                    <Plus className="h-4 w-4" /> New template
                  </Button>
                }
              />
            )}
          </CardContent>
        )}

        {tab === "logs" && (
          <>
            <div className="flex items-center gap-2 border-b border-slate-100 p-3">
              <Select
                aria-label="Filter logs"
                value={logStatus}
                onChange={(event) => {
                  setLogStatus(event.target.value);
                  setLogPage(1);
                }}
                className="h-9 w-40 text-xs"
              >
                <option value="">All statuses</option>
                <option value="queued">Queued</option>
                <option value="sent">Sent</option>
                <option value="delivered">Delivered</option>
                <option value="failed">Failed</option>
              </Select>
            </div>
            {logsQuery.isLoading ? (
              <div className="space-y-2 p-4">
                {Array.from({ length: 5 }).map((_, index) => (
                  <Skeleton key={index} className="h-11" />
                ))}
              </div>
            ) : logs && logs.items.length > 0 ? (
              <>
                <Table>
                  <THead>
                    <TR>
                      <TH>Recipient</TH>
                      <TH>Channel</TH>
                      <TH>Status</TH>
                      <TH>Scheduled</TH>
                      <TH>Sent</TH>
                      <TH>Error</TH>
                    </TR>
                  </THead>
                  <TBody>
                    {logs.items.map((log) => (
                      <TR key={log.id}>
                        <TD className="font-medium text-slate-700">{log.recipient}</TD>
                        <TD>{titleCase(log.channel)}</TD>
                        <TD>
                          <Badge tone={log.status} />
                        </TD>
                        <TD>{formatDateTime(log.scheduled_for)}</TD>
                        <TD>{formatDateTime(log.sent_at)}</TD>
                        <TD className="max-w-[220px] truncate text-xs text-rose-600">
                          {log.error ?? "—"}
                        </TD>
                      </TR>
                    ))}
                  </TBody>
                </Table>
                <Pagination
                  page={logs.page}
                  pages={logs.pages}
                  total={logs.total}
                  onPage={setLogPage}
                />
              </>
            ) : (
              <EmptyState
                icon={CheckCircle2}
                title="No reminder activity"
                description="Run reminders to generate delivery logs."
              />
            )}
          </>
        )}
      </Card>

      <Dialog
        open={ruleOpen}
        onOpenChange={(value) => {
          setRuleOpen(value);
          setError(null);
        }}
        title="New reminder rule"
        description="Choose when to nudge guardians about installments."
      >
        <form
          className="space-y-4"
          onSubmit={(event) => {
            event.preventDefault();
            setError(null);
            createRule.mutate();
          }}
        >
          {error && (
            <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
              {error}
            </div>
          )}
          <div className="space-y-1.5">
            <Label htmlFor="rule_name">Rule name</Label>
            <Input
              id="rule_name"
              required
              placeholder="Three days before due"
              value={ruleForm.name}
              onChange={(event) =>
                setRuleForm((current) => ({ ...current, name: event.target.value }))
              }
            />
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label htmlFor="rule_type">Type</Label>
              <Select
                id="rule_type"
                value={ruleForm.reminder_type}
                onChange={(event) =>
                  setRuleForm((current) => ({ ...current, reminder_type: event.target.value }))
                }
              >
                <option value="pre_due">Pre-due</option>
                <option value="overdue">Overdue</option>
              </Select>
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="rule_days">Days offset</Label>
              <Input
                id="rule_days"
                type="number"
                min="-365"
                max="365"
                required
                value={ruleForm.timing_days}
                onChange={(event) =>
                  setRuleForm((current) => ({ ...current, timing_days: event.target.value }))
                }
              />
              <p className="text-[11px] text-slate-400">
                Positive = before due date, negative = after.
              </p>
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="rule_time">Send at</Label>
              <Input
                id="rule_time"
                type="time"
                required
                value={ruleForm.send_time}
                onChange={(event) =>
                  setRuleForm((current) => ({ ...current, send_time: event.target.value }))
                }
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="rule_channel">Channel</Label>
              <Select
                id="rule_channel"
                value={ruleForm.channel}
                onChange={(event) =>
                  setRuleForm((current) => ({ ...current, channel: event.target.value }))
                }
              >
                <option value="whatsapp">WhatsApp</option>
                <option value="sms">SMS</option>
                <option value="email">Email</option>
              </Select>
            </div>
            <div className="space-y-1.5 sm:col-span-2">
              <Label htmlFor="rule_template">Template</Label>
              <Select
                id="rule_template"
                value={ruleForm.template_id}
                onChange={(event) =>
                  setRuleForm((current) => ({ ...current, template_id: event.target.value }))
                }
              >
                <option value="">Default message</option>
                {templates.map((template) => (
                  <option key={template.id} value={template.id}>
                    {template.name}
                  </option>
                ))}
              </Select>
            </div>
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setRuleOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={createRule.isPending}>
              {createRule.isPending ? "Saving…" : "Create rule"}
            </Button>
          </div>
        </form>
      </Dialog>

      <Dialog
        open={templateOpen}
        onOpenChange={(value) => {
          setTemplateOpen(value);
          setError(null);
        }}
        title="New WhatsApp template"
        description="Drafts are saved locally; submit to Meta for approval separately."
      >
        <form
          className="space-y-4"
          onSubmit={(event) => {
            event.preventDefault();
            setError(null);
            createTemplate.mutate();
          }}
        >
          {error && (
            <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
              {error}
            </div>
          )}
          <div className="space-y-1.5">
            <Label htmlFor="template_name">Display name</Label>
            <Input
              id="template_name"
              required
              placeholder="Fee due reminder"
              value={templateForm.name}
              onChange={(event) =>
                setTemplateForm((current) => ({ ...current, name: event.target.value }))
              }
            />
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label htmlFor="meta_name">Meta template name</Label>
              <Input
                id="meta_name"
                required
                placeholder="fee_due_reminder"
                value={templateForm.meta_template_name}
                onChange={(event) =>
                  setTemplateForm((current) => ({ ...current, meta_template_name: event.target.value }))
                }
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="template_lang">Language</Label>
              <Input
                id="template_lang"
                required
                value={templateForm.language}
                onChange={(event) =>
                  setTemplateForm((current) => ({ ...current, language: event.target.value }))
                }
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="template_category">Category</Label>
              <Select
                id="template_category"
                value={templateForm.category}
                onChange={(event) =>
                  setTemplateForm((current) => ({ ...current, category: event.target.value }))
                }
              >
                <option value="UTILITY">Utility</option>
                <option value="MARKETING">Marketing</option>
                <option value="AUTHENTICATION">Authentication</option>
              </Select>
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="template_vars">Variables</Label>
              <Input
                id="template_vars"
                placeholder="parent_name, amount, due_date"
                value={templateForm.variables}
                onChange={(event) =>
                  setTemplateForm((current) => ({ ...current, variables: event.target.value }))
                }
              />
            </div>
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="template_body">Message body</Label>
            <Textarea
              id="template_body"
              rows={4}
              required
              placeholder="Hi {{parent_name}}, a fee of ₹{{amount}} is due on {{due_date}}."
              value={templateForm.body}
              onChange={(event) =>
                setTemplateForm((current) => ({ ...current, body: event.target.value }))
              }
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setTemplateOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={createTemplate.isPending}>
              {createTemplate.isPending ? "Saving…" : "Save template"}
            </Button>
          </div>
        </form>
      </Dialog>
    </div>
  );
}
