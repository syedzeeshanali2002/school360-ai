"use client";

import { useMutation } from "@tanstack/react-query";
import {
  ArrowUp,
  Bot,
  Sparkles,
  TrendingUp,
  User,
  Wand2,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";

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
import { Textarea } from "@/components/ui/textarea";
import { useWorkspace } from "@/hooks/use-workspace";
import { ApiError, apiFetch } from "@/lib/api";
import type { AskResponse } from "@/lib/types";
import { formatCurrency, titleCase } from "@/lib/utils";

interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  text: string;
  response?: AskResponse;
}

const starters = [
  "How much fee did we collect this month?",
  "What is our total outstanding fees?",
  "Which class has the highest pending fees?",
  "Show me this month's expenses breakdown",
  "What is our projected collection next month?",
  "Are there any expense anomalies?",
];

const moneyKey = /(amount|collected|expense|revenue|outstanding|expected|surplus|fee|balance|total)/i;

function formatValue(key: string, value: unknown): string {
  if (value === null || value === undefined) return "—";
  if (typeof value === "number") {
    return moneyKey.test(key) ? formatCurrency(value) : String(value);
  }
  if (typeof value === "string") {
    return moneyKey.test(key) && Number.isFinite(Number(value)) && value !== ""
      ? formatCurrency(value)
      : value;
  }
  return JSON.stringify(value);
}

function DataPreview({ data }: { data: Record<string, unknown> }) {
  const entries = Object.entries(data);
  if (entries.length === 0) return null;
  return (
    <div className="mt-3 grid gap-2 sm:grid-cols-2">
      {entries.map(([key, value]) => {
        if (Array.isArray(value)) {
          if (value.length === 0) return null;
          const first = value[0];
          if (first && typeof first === "object") {
            const columns = Object.keys(first as Record<string, unknown>).slice(0, 4);
            return (
              <div key={key} className="sm:col-span-2 rounded-xl border border-slate-200 bg-white p-3">
                <p className="mb-2 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                  {titleCase(key)}
                </p>
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="text-slate-400">
                      <tr>
                        {columns.map((column) => (
                          <th key={column} className="pb-1 pr-3 font-medium">
                            {titleCase(column)}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {(value as Array<Record<string, unknown>>).slice(0, 5).map((row, index) => (
                        <tr key={index}>
                          {columns.map((column) => (
                            <td key={column} className="py-1 pr-3 text-slate-700">
                              {formatValue(column, row[column])}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            );
          }
          return (
            <div key={key} className="rounded-xl border border-slate-200 bg-white p-3">
              <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                {titleCase(key)}
              </p>
              <div className="mt-1 flex flex-wrap gap-1">
                {(value as unknown[]).slice(0, 6).map((item, index) => (
                  <span key={index} className="rounded-full bg-slate-100 px-2 py-0.5 text-xs text-slate-600">
                    {formatValue(key, item)}
                  </span>
                ))}
              </div>
            </div>
          );
        }
        return (
          <div key={key} className="rounded-xl border border-slate-200 bg-white p-3">
            <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
              {titleCase(key)}
            </p>
            <p className="mt-1 text-sm font-semibold text-slate-800">
              {formatValue(key, value)}
            </p>
          </div>
        );
      })}
    </div>
  );
}

export default function AssistantPage() {
  const { schoolId, branchId } = useWorkspace();
  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [error, setError] = useState<string | null>(null);
  const bottomRef = useRef<HTMLDivElement | null>(null);

  const askMutation = useMutation({
    mutationFn: (input: string) =>
      apiFetch<AskResponse>("/ai/ask", {
        method: "POST",
        body: JSON.stringify({
          question: input,
          school_id: schoolId,
          branch_id: branchId,
        }),
      }),
    onSuccess: (response) => {
      setMessages((current) => [
        ...current,
        {
          id: `a-${Date.now()}`,
          role: "assistant",
          text: response.answer,
          response,
        },
      ]);
    },
    onError: (err) => {
      setError(err instanceof ApiError ? err.message : "The assistant could not answer");
    },
  });

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, askMutation.isPending]);

  function submit(input: string) {
    const trimmed = input.trim();
    if (trimmed.length < 3 || askMutation.isPending || !schoolId) return;
    setError(null);
    setMessages((current) => [
      ...current,
      { id: `u-${Date.now()}`, role: "user", text: trimmed },
    ]);
    setQuestion("");
    askMutation.mutate(trimmed);
  }

  return (
    <div className="grid gap-5 xl:grid-cols-[1fr_320px]">
      <Card className="flex min-h-[70vh] flex-col">
        <CardHeader className="flex-row items-center justify-between border-b border-slate-100 pb-4">
          <div className="flex items-center gap-3">
            <span className="flex h-10 w-10 items-center justify-center rounded-2xl bg-brand-600 text-white">
              <Bot className="h-5 w-5" />
            </span>
            <div>
              <CardTitle>Finance copilot</CardTitle>
              <CardDescription>Answers grounded in your live ledger</CardDescription>
            </div>
          </div>
          <Badge tone="active">Grounded</Badge>
        </CardHeader>

        <CardContent className="flex-1 space-y-4 overflow-y-auto p-5">
          {messages.length === 0 && (
            <EmptyState
              icon={Sparkles}
              title="Ask anything about your school's money"
              description="Try one of the prompts on the right or type your own question below. The assistant only reads your data — it never writes."
            />
          )}

          {messages.map((message) => (
            <div
              key={message.id}
              className={
                message.role === "user"
                  ? "flex justify-end"
                  : "flex justify-start"
              }
            >
              <div
                className={
                  message.role === "user"
                    ? "max-w-[85%] rounded-2xl rounded-br-md bg-brand-600 px-4 py-3 text-sm text-white"
                    : "max-w-[92%] rounded-2xl rounded-bl-md border border-slate-200 bg-white px-4 py-3 text-sm text-slate-700 shadow-sm"
                }
              >
                <div className="mb-1 flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wide opacity-70">
                  {message.role === "user" ? (
                    <>
                      <User className="h-3 w-3" /> You
                    </>
                  ) : (
                    <>
                      <Bot className="h-3 w-3" /> Copilot
                      {message.response && (
                        <span className="ml-1 rounded bg-slate-100 px-1.5 py-0.5 text-slate-500">
                          {titleCase(message.response.intent)}
                        </span>
                      )}
                    </>
                  )}
                </div>
                <p className="whitespace-pre-wrap leading-relaxed">{message.text}</p>
                {message.response && (
                  <>
                    <DataPreview data={message.response.data} />
                    {message.response.suggested_follow_ups.length > 0 && (
                      <div className="mt-3 flex flex-wrap gap-1.5">
                        {message.response.suggested_follow_ups.map((followUp) => (
                          <button
                            key={followUp}
                            type="button"
                            onClick={() => submit(followUp)}
                            className="rounded-full border border-brand-200 bg-brand-50 px-2.5 py-1 text-xs font-medium text-brand-700 hover:bg-brand-100"
                          >
                            {followUp}
                          </button>
                        ))}
                      </div>
                    )}
                  </>
                )}
              </div>
            </div>
          ))}

          {askMutation.isPending && (
            <div className="flex justify-start">
              <div className="flex items-center gap-2 rounded-2xl border border-slate-200 bg-white px-4 py-3 text-sm text-slate-500 shadow-sm">
                <span className="h-2 w-2 animate-bounce rounded-full bg-brand-500 [animation-delay:-0.2s]" />
                <span className="h-2 w-2 animate-bounce rounded-full bg-brand-500 [animation-delay:-0.1s]" />
                <span className="h-2 w-2 animate-bounce rounded-full bg-brand-500" />
                Reading your numbers…
              </div>
            </div>
          )}
          <div ref={bottomRef} />
        </CardContent>

        <div className="border-t border-slate-100 p-4">
          {error && (
            <div className="mb-2 rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
              {error}
            </div>
          )}
          <form
            className="flex items-end gap-2"
            onSubmit={(event) => {
              event.preventDefault();
              submit(question);
            }}
          >
            <Textarea
              rows={2}
              placeholder="Ask about collections, dues, expenses or forecasts…"
              value={question}
              onChange={(event) => setQuestion(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter" && !event.shiftKey) {
                  event.preventDefault();
                  submit(question);
                }
              }}
              className="min-h-[48px]"
            />
            <Button
              type="submit"
              size="icon"
              className="h-11 w-11 shrink-0"
              disabled={askMutation.isPending || question.trim().length < 3 || !schoolId}
              aria-label="Send question"
            >
              <ArrowUp className="h-4 w-4" />
            </Button>
          </form>
          <p className="mt-2 text-[11px] text-slate-400">
            Read-only · answers use deterministic analytics, then AI phrasing. No SQL is executed.
          </p>
        </div>
      </Card>

      <div className="space-y-5">
        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="flex items-center gap-2">
              <Wand2 className="h-4 w-4 text-brand-600" /> Try asking
            </CardTitle>
            <CardDescription>One tap to run a grounded query</CardDescription>
          </CardHeader>
          <CardContent className="space-y-2 pt-0">
            {starters.map((starter) => (
              <button
                key={starter}
                type="button"
                onClick={() => submit(starter)}
                disabled={askMutation.isPending || !schoolId}
                className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-left text-xs font-medium text-slate-600 transition hover:border-brand-200 hover:bg-brand-50 hover:text-brand-700 disabled:opacity-50"
              >
                {starter}
              </button>
            ))}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="flex items-center gap-2">
              <TrendingUp className="h-4 w-4 text-emerald-600" /> What it knows
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 pt-0 text-xs text-slate-600">
            {[
              "Collections and outstanding balances",
              "Class and branch performance",
              "Expense breakdowns and anomalies",
              "Surplus, forecasts and comparisons",
              "Overdue student follow-up lists",
            ].map((item) => (
              <p key={item} className="flex items-start gap-2">
                <span className="mt-1 h-1.5 w-1.5 rounded-full bg-emerald-500" />
                {item}
              </p>
            ))}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
