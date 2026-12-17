"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  BadgeCheck,
  Check,
  ImageIcon,
  Megaphone,
  Plus,
  Sparkles,
  Target,
  UserRoundPlus,
  X,
} from "lucide-react";
import Image from "next/image";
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
import { API_BASE, ApiError, apiFetch } from "@/lib/api";
import type {
  AIArtifact,
  Campaign,
  Lead,
  Paginated,
} from "@/lib/types";
import { formatCurrency, formatDate, qs, titleCase, todayISO } from "@/lib/utils";

type Tab = "campaigns" | "leads" | "studio";

const stages = ["new", "contacted", "qualified", "visit_scheduled", "enrolled", "lost"];
const assetOrigin = API_BASE.replace(/\/api\/v1\/?$/, "");

function assetUrl(url: string | null) {
  if (!url) return null;
  return url.startsWith("/") ? `${assetOrigin}${url}` : url;
}

export default function MarketingPage() {
  const { schoolId, branchId, classes } = useWorkspace();
  const queryClient = useQueryClient();
  const [tab, setTab] = useState<Tab>("campaigns");
  const [leadPage, setLeadPage] = useState(1);
  const [leadStage, setLeadStage] = useState("");
  const [leadSearch, setLeadSearch] = useState("");
  const [campaignOpen, setCampaignOpen] = useState(false);
  const [leadOpen, setLeadOpen] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [campaignForm, setCampaignForm] = useState({
    name: "",
    campaign_type: "admission",
    channel: "whatsapp",
    budget: "",
    start_date: todayISO(),
    end_date: "",
    target_audience: "",
    description: "",
  });
  const [leadForm, setLeadForm] = useState({
    student_name: "",
    parent_name: "",
    phone: "",
    email: "",
    grade_interested: "",
    source: "website",
    estimated_value: "",
    notes: "",
    campaign_id: "",
  });
  const [contentForm, setContentForm] = useState({
    artifact_type: "social_caption",
    tone: "professional",
    prompt: "",
  });
  const [posterForm, setPosterForm] = useState({
    poster_type: "admission",
    prompt: "",
  });

  const campaignsQuery = useQuery({
    queryKey: ["campaigns", schoolId],
    enabled: Boolean(schoolId),
    queryFn: () => apiFetch<Campaign[]>(`/marketing/campaigns${qs({ school_id: schoolId })}`),
  });

  const leadsQuery = useQuery({
    queryKey: ["leads", { schoolId, leadStage, leadSearch, leadPage }],
    enabled: Boolean(schoolId) && tab === "leads",
    queryFn: () =>
      apiFetch<Paginated<Lead>>(
        `/marketing/leads${qs({
          school_id: schoolId,
          stage: leadStage || undefined,
          search: leadSearch.trim() || undefined,
          page: leadPage,
          page_size: 20,
        })}`,
      ),
  });

  const artifactsQuery = useQuery({
    queryKey: ["artifacts", schoolId],
    enabled: Boolean(schoolId) && tab === "studio",
    queryFn: () => apiFetch<AIArtifact[]>(`/marketing/ai/artifacts${qs({ school_id: schoolId })}`),
  });

  const createCampaign = useMutation({
    mutationFn: () =>
      apiFetch<Campaign>("/marketing/campaigns", {
        method: "POST",
        body: JSON.stringify({
          school_id: schoolId,
          name: campaignForm.name.trim(),
          campaign_type: campaignForm.campaign_type,
          channel: campaignForm.channel,
          budget: Number(campaignForm.budget || 0).toFixed(2),
          start_date: campaignForm.start_date || null,
          end_date: campaignForm.end_date || null,
          target_audience: campaignForm.target_audience.trim() || null,
          description: campaignForm.description.trim() || null,
        }),
      }),
    onSuccess: () => {
      toast.success("Campaign created as draft");
      setCampaignOpen(false);
      setCampaignForm({
        name: "",
        campaign_type: "admission",
        channel: "whatsapp",
        budget: "",
        start_date: todayISO(),
        end_date: "",
        target_audience: "",
        description: "",
      });
      void queryClient.invalidateQueries({ queryKey: ["campaigns"] });
    },
    onError: (err) =>
      setError(err instanceof ApiError ? err.message : "Unable to create campaign"),
  });

  const approveCampaign = useMutation({
    mutationFn: (campaign: Campaign) =>
      apiFetch(`/marketing/campaigns/${campaign.id}`, {
        method: "PATCH",
        body: JSON.stringify({ status: "approved" }),
      }),
    onSuccess: () => {
      toast.success("Campaign approved");
      void queryClient.invalidateQueries({ queryKey: ["campaigns"] });
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Unable to approve"),
  });

  const createLead = useMutation({
    mutationFn: () =>
      apiFetch<Lead>("/marketing/leads", {
        method: "POST",
        body: JSON.stringify({
          school_id: schoolId,
          branch_id: branchId,
          campaign_id: leadForm.campaign_id || null,
          student_name: leadForm.student_name.trim(),
          parent_name: leadForm.parent_name.trim(),
          phone: leadForm.phone.trim(),
          email: leadForm.email.trim() || null,
          grade_interested: leadForm.grade_interested.trim() || null,
          source: leadForm.source,
          estimated_value: Number(leadForm.estimated_value || 0).toFixed(2),
          notes: leadForm.notes.trim() || null,
        }),
      }),
    onSuccess: () => {
      toast.success("Lead added");
      setLeadOpen(false);
      setLeadForm({
        student_name: "",
        parent_name: "",
        phone: "",
        email: "",
        grade_interested: "",
        source: "website",
        estimated_value: "",
        notes: "",
        campaign_id: "",
      });
      void queryClient.invalidateQueries({ queryKey: ["leads"] });
    },
    onError: (err) =>
      setError(err instanceof ApiError ? err.message : "Unable to add lead"),
  });

  const updateLead = useMutation({
    mutationFn: ({ lead, stage }: { lead: Lead; stage: string }) =>
      apiFetch(`/marketing/leads/${lead.id}`, {
        method: "PATCH",
        body: JSON.stringify({ stage }),
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["leads"] });
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Unable to update lead"),
  });

  const convertLead = useMutation({
    mutationFn: ({ lead, admissionNo }: { lead: Lead; admissionNo: string }) =>
      apiFetch(
        `/marketing/leads/${lead.id}/convert${qs({
          admission_no: admissionNo,
          class_id: lead.grade_interested ?? undefined,
        })}`,
        { method: "POST" },
      ),
    onSuccess: () => {
      toast.success("Lead converted to student");
      void queryClient.invalidateQueries({ queryKey: ["leads"] });
      void queryClient.invalidateQueries({ queryKey: ["students"] });
    },
    onError: (err) =>
      toast.error(err instanceof ApiError ? err.message : "Unable to convert lead"),
  });

  const generateContent = useMutation({
    mutationFn: () =>
      apiFetch<AIArtifact>("/marketing/ai/content", {
        method: "POST",
        body: JSON.stringify({
          school_id: schoolId,
          artifact_type: contentForm.artifact_type,
          tone: contentForm.tone,
          prompt: contentForm.prompt.trim(),
        }),
      }),
    onSuccess: () => {
      toast.success("Content drafted · awaiting approval");
      setContentForm((current) => ({ ...current, prompt: "" }));
      void queryClient.invalidateQueries({ queryKey: ["artifacts"] });
    },
    onError: (err) =>
      toast.error(err instanceof ApiError ? err.message : "Generation failed"),
  });

  const generatePoster = useMutation({
    mutationFn: () =>
      apiFetch<AIArtifact>("/marketing/ai/poster", {
        method: "POST",
        body: JSON.stringify({
          school_id: schoolId,
          poster_type: posterForm.poster_type,
          prompt: posterForm.prompt.trim(),
        }),
      }),
    onSuccess: () => {
      toast.success("Poster drafted · awaiting approval");
      setPosterForm((current) => ({ ...current, prompt: "" }));
      void queryClient.invalidateQueries({ queryKey: ["artifacts"] });
    },
    onError: (err) =>
      toast.error(err instanceof ApiError ? err.message : "Generation failed"),
  });

  const approveArtifact = useMutation({
    mutationFn: ({ artifact, approved }: { artifact: AIArtifact; approved: boolean }) =>
      apiFetch(`/marketing/ai/artifacts/${artifact.id}/approve`, {
        method: "POST",
        body: JSON.stringify({ approved }),
      }),
    onSuccess: () => {
      toast.success("Artifact updated");
      void queryClient.invalidateQueries({ queryKey: ["artifacts"] });
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Unable to update"),
  });

  const campaigns = campaignsQuery.data ?? [];
  const leads = leadsQuery.data;
  const artifacts = artifactsQuery.data ?? [];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold tracking-tight text-slate-900">Marketing</h2>
          <p className="text-sm text-slate-500">
            Admission campaigns, lead pipeline and AI content with human approval.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button
            variant="secondary"
            onClick={() => {
              setError(null);
              setLeadOpen(true);
            }}
          >
            <UserRoundPlus className="h-4 w-4" /> Add lead
          </Button>
          <Button
            onClick={() => {
              setError(null);
              setCampaignOpen(true);
            }}
          >
            <Plus className="h-4 w-4" /> New campaign
          </Button>
        </div>
      </div>

      <div className="flex w-fit rounded-xl bg-slate-100 p-0.5 text-xs font-semibold">
        {(["campaigns", "leads", "studio"] as Tab[]).map((value) => (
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
            {value === "studio" ? "AI studio" : titleCase(value)}
          </button>
        ))}
      </div>

      {tab === "campaigns" && (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {campaignsQuery.isLoading ? (
            Array.from({ length: 3 }).map((_, index) => <Skeleton key={index} className="h-44" />)
          ) : campaigns.length > 0 ? (
            campaigns.map((campaign) => (
              <Card key={campaign.id} className="flex flex-col p-5">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <p className="font-semibold text-slate-900">{campaign.name}</p>
                    <p className="text-xs text-slate-500">
                      {titleCase(campaign.campaign_type)} · {titleCase(campaign.channel)}
                    </p>
                  </div>
                  <Badge tone={campaign.status} />
                </div>
                <p className="mt-3 line-clamp-2 text-sm text-slate-600">
                  {campaign.description ?? campaign.target_audience ?? "No description"}
                </p>
                <div className="mt-4 grid grid-cols-2 gap-3 text-xs">
                  <div className="rounded-xl bg-slate-50 p-2.5">
                    <p className="text-slate-500">Budget</p>
                    <p className="font-semibold text-slate-800">
                      {formatCurrency(campaign.budget)}
                    </p>
                  </div>
                  <div className="rounded-xl bg-slate-50 p-2.5">
                    <p className="text-slate-500">Spend</p>
                    <p className="font-semibold text-slate-800">
                      {formatCurrency(campaign.spend)}
                    </p>
                  </div>
                </div>
                <div className="mt-3 flex items-center justify-between text-xs text-slate-400">
                  <span>{formatDate(campaign.start_date)}</span>
                  {campaign.status === "draft" && (
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => approveCampaign.mutate(campaign)}
                    >
                      <BadgeCheck className="h-3.5 w-3.5" /> Approve
                    </Button>
                  )}
                </div>
              </Card>
            ))
          ) : (
            <Card className="md:col-span-2 xl:col-span-3">
              <EmptyState
                icon={Megaphone}
                title="No campaigns yet"
                description="Launch an admission campaign and track spend, leads and conversions."
                action={
                  <Button size="sm" onClick={() => setCampaignOpen(true)}>
                    <Plus className="h-4 w-4" /> New campaign
                  </Button>
                }
              />
            </Card>
          )}
        </div>
      )}

      {tab === "leads" && (
        <Card>
          <div className="flex flex-wrap items-center gap-2 border-b border-slate-100 p-4">
            <Input
              placeholder="Search leads by name or phone"
              value={leadSearch}
              onChange={(event) => {
                setLeadSearch(event.target.value);
                setLeadPage(1);
              }}
              className="min-w-[220px] flex-1"
            />
            <Select
              value={leadStage}
              onChange={(event) => {
                setLeadStage(event.target.value);
                setLeadPage(1);
              }}
              className="w-40"
            >
              <option value="">All stages</option>
              {stages.map((stage) => (
                <option key={stage} value={stage}>
                  {titleCase(stage)}
                </option>
              ))}
            </Select>
          </div>
          {leadsQuery.isLoading ? (
            <div className="space-y-2 p-4">
              {Array.from({ length: 5 }).map((_, index) => (
                <Skeleton key={index} className="h-12" />
              ))}
            </div>
          ) : leads && leads.items.length > 0 ? (
            <>
              <Table>
                <THead>
                  <TR>
                    <TH>Lead</TH>
                    <TH>Contact</TH>
                    <TH>Grade</TH>
                    <TH>Value</TH>
                    <TH>Stage</TH>
                    <TH className="text-right">Actions</TH>
                  </TR>
                </THead>
                <TBody>
                  {leads.items.map((lead) => (
                    <TR key={lead.id}>
                      <TD>
                        <p className="font-semibold text-slate-800">{lead.student_name}</p>
                        <p className="text-xs text-slate-400">Parent: {lead.parent_name}</p>
                      </TD>
                      <TD>
                        <p>{lead.phone}</p>
                        <p className="text-xs text-slate-400">{lead.email ?? lead.source}</p>
                      </TD>
                      <TD>{lead.grade_interested ?? "—"}</TD>
                      <TD>{formatCurrency(lead.estimated_value)}</TD>
                      <TD>
                        <Select
                          value={lead.stage}
                          onChange={(event) =>
                            updateLead.mutate({ lead, stage: event.target.value })
                          }
                          className="h-8 w-36 text-xs"
                        >
                          {stages.map((stage) => (
                            <option key={stage} value={stage}>
                              {titleCase(stage)}
                            </option>
                          ))}
                        </Select>
                      </TD>
                      <TD className="text-right">
                        {lead.converted_student_id ? (
                          <Badge tone="active">Converted</Badge>
                        ) : (
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => {
                              const admissionNo =
                                prompt("Admission number for the new student", `ADM-${Date.now()}`);
                              if (admissionNo) {
                                convertLead.mutate({ lead, admissionNo });
                              }
                            }}
                          >
                            <Target className="h-3.5 w-3.5" /> Convert
                          </Button>
                        )}
                      </TD>
                    </TR>
                  ))}
                </TBody>
              </Table>
              <Pagination
                page={leads.page}
                pages={leads.pages}
                total={leads.total}
                onPage={setLeadPage}
              />
            </>
          ) : (
            <EmptyState
              icon={Target}
              title="No leads yet"
              description="Add enquiries to build your admission pipeline."
              action={
                <Button size="sm" onClick={() => setLeadOpen(true)}>
                  <UserRoundPlus className="h-4 w-4" /> Add lead
                </Button>
              }
            />
          )}
        </Card>
      )}

      {tab === "studio" && (
        <div className="grid gap-5 xl:grid-cols-2">
          <Card>
            <CardHeader className="pb-3">
              <CardTitle className="flex items-center gap-2">
                <Sparkles className="h-4 w-4 text-brand-600" /> Generate content
              </CardTitle>
              <CardDescription>Drafts are held for human approval</CardDescription>
            </CardHeader>
            <CardContent>
              <form
                className="space-y-3"
                onSubmit={(event) => {
                  event.preventDefault();
                  generateContent.mutate();
                }}
              >
                <div className="grid gap-3 sm:grid-cols-2">
                  <div className="space-y-1.5">
                    <Label htmlFor="artifact_type">Type</Label>
                    <Select
                      id="artifact_type"
                      value={contentForm.artifact_type}
                      onChange={(event) =>
                        setContentForm((current) => ({ ...current, artifact_type: event.target.value }))
                      }
                    >
                      <option value="social_caption">Social caption</option>
                      <option value="email">Email</option>
                      <option value="whatsapp">WhatsApp broadcast</option>
                      <option value="blog">Blog post</option>
                    </Select>
                  </div>
                  <div className="space-y-1.5">
                    <Label htmlFor="tone">Tone</Label>
                    <Select
                      id="tone"
                      value={contentForm.tone}
                      onChange={(event) =>
                        setContentForm((current) => ({ ...current, tone: event.target.value }))
                      }
                    >
                      <option value="professional">Professional</option>
                      <option value="warm">Warm</option>
                      <option value="enthusiastic">Enthusiastic</option>
                    </Select>
                  </div>
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="content_prompt">Brief</Label>
                  <Textarea
                    id="content_prompt"
                    rows={4}
                    required
                    placeholder="Admissions open for 2026-27. Highlight our science labs and small class sizes."
                    value={contentForm.prompt}
                    onChange={(event) =>
                      setContentForm((current) => ({ ...current, prompt: event.target.value }))
                    }
                  />
                </div>
                <Button type="submit" disabled={generateContent.isPending || contentForm.prompt.length < 3}>
                  {generateContent.isPending ? "Generating…" : "Generate draft"}
                </Button>
              </form>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-3">
              <CardTitle className="flex items-center gap-2">
                <ImageIcon className="h-4 w-4 text-emerald-600" /> Generate poster
              </CardTitle>
              <CardDescription>Create a visual for admissions or events</CardDescription>
            </CardHeader>
            <CardContent>
              <form
                className="space-y-3"
                onSubmit={(event) => {
                  event.preventDefault();
                  generatePoster.mutate();
                }}
              >
                <div className="space-y-1.5">
                  <Label htmlFor="poster_type">Poster type</Label>
                  <Select
                    id="poster_type"
                    value={posterForm.poster_type}
                    onChange={(event) =>
                      setPosterForm((current) => ({ ...current, poster_type: event.target.value }))
                    }
                  >
                    <option value="admission">Admissions</option>
                    <option value="event">Event</option>
                    <option value="results">Results</option>
                  </Select>
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="poster_prompt">Prompt</Label>
                  <Textarea
                    id="poster_prompt"
                    rows={4}
                    required
                    placeholder="Bright, welcoming poster for primary admissions"
                    value={posterForm.prompt}
                    onChange={(event) =>
                      setPosterForm((current) => ({ ...current, prompt: event.target.value }))
                    }
                  />
                </div>
                <Button
                  type="submit"
                  variant="secondary"
                  disabled={generatePoster.isPending || posterForm.prompt.length < 3}
                >
                  {generatePoster.isPending ? "Generating…" : "Generate poster"}
                </Button>
              </form>
            </CardContent>
          </Card>

          <Card className="xl:col-span-2">
            <CardHeader className="pb-3">
              <CardTitle>AI artifacts</CardTitle>
              <CardDescription>Approve before anything is published</CardDescription>
            </CardHeader>
            <CardContent className="space-y-3 pt-0">
              {artifactsQuery.isLoading ? (
                <Skeleton className="h-24" />
              ) : artifacts.length > 0 ? (
                artifacts.map((artifact) => (
                  <div key={artifact.id} className="rounded-2xl border border-slate-200 p-4">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <p className="font-semibold text-slate-800">
                          {artifact.title ?? titleCase(artifact.artifact_type)}
                        </p>
                        <Badge tone={artifact.status} />
                        <span className="text-xs text-slate-400">{artifact.provider}</span>
                      </div>
                      {artifact.status === "pending_approval" && (
                        <div className="flex gap-1">
                          <Button
                            size="sm"
                            variant="success"
                            onClick={() => approveArtifact.mutate({ artifact, approved: true })}
                          >
                            <Check className="h-3.5 w-3.5" /> Approve
                          </Button>
                          <Button
                            size="sm"
                            variant="secondary"
                            onClick={() => approveArtifact.mutate({ artifact, approved: false })}
                          >
                            <X className="h-3.5 w-3.5" /> Reject
                          </Button>
                        </div>
                      )}
                    </div>
                    {artifact.image_url && (
                      <Image
                        src={assetUrl(artifact.image_url) ?? ""}
                        alt={artifact.title ?? "AI poster"}
                        width={640}
                        height={420}
                        unoptimized
                        className="mt-3 max-h-64 w-auto rounded-xl border border-slate-100 object-contain"
                      />
                    )}
                    {artifact.content && (
                      <p className="mt-2 whitespace-pre-wrap text-sm text-slate-600">
                        {artifact.content}
                      </p>
                    )}
                    <p className="mt-2 text-[11px] text-slate-400">
                      Created {formatDate(artifact.created_at)}
                    </p>
                  </div>
                ))
              ) : (
                <EmptyState
                  icon={Sparkles}
                  title="No AI drafts yet"
                  description="Generate content or a poster to start."
                />
              )}
            </CardContent>
          </Card>
        </div>
      )}

      <Dialog
        open={campaignOpen}
        onOpenChange={(value) => {
          setCampaignOpen(value);
          setError(null);
        }}
        title="New campaign"
        description="Plan an admissions or awareness campaign."
      >
        <form
          className="space-y-4"
          onSubmit={(event) => {
            event.preventDefault();
            setError(null);
            createCampaign.mutate();
          }}
        >
          {error && (
            <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
              {error}
            </div>
          )}
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5 sm:col-span-2">
              <Label htmlFor="campaign_name">Name</Label>
              <Input
                id="campaign_name"
                required
                placeholder="Admissions 2026-27"
                value={campaignForm.name}
                onChange={(event) =>
                  setCampaignForm((current) => ({ ...current, name: event.target.value }))
                }
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="campaign_type">Type</Label>
              <Select
                id="campaign_type"
                value={campaignForm.campaign_type}
                onChange={(event) =>
                  setCampaignForm((current) => ({ ...current, campaign_type: event.target.value }))
                }
              >
                <option value="admission">Admission</option>
                <option value="awareness">Awareness</option>
                <option value="event">Event</option>
                <option value="retention">Retention</option>
              </Select>
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="campaign_channel">Channel</Label>
              <Select
                id="campaign_channel"
                value={campaignForm.channel}
                onChange={(event) =>
                  setCampaignForm((current) => ({ ...current, channel: event.target.value }))
                }
              >
                <option value="whatsapp">WhatsApp</option>
                <option value="sms">SMS</option>
                <option value="email">Email</option>
                <option value="social">Social</option>
                <option value="offline">Offline</option>
              </Select>
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="campaign_budget">Budget</Label>
              <Input
                id="campaign_budget"
                type="number"
                min="0"
                step="0.01"
                value={campaignForm.budget}
                onChange={(event) =>
                  setCampaignForm((current) => ({ ...current, budget: event.target.value }))
                }
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="campaign_audience">Target audience</Label>
              <Input
                id="campaign_audience"
                placeholder="Parents of primary grades"
                value={campaignForm.target_audience}
                onChange={(event) =>
                  setCampaignForm((current) => ({ ...current, target_audience: event.target.value }))
                }
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="campaign_start">Start</Label>
              <Input
                id="campaign_start"
                type="date"
                value={campaignForm.start_date}
                onChange={(event) =>
                  setCampaignForm((current) => ({ ...current, start_date: event.target.value }))
                }
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="campaign_end">End</Label>
              <Input
                id="campaign_end"
                type="date"
                value={campaignForm.end_date}
                onChange={(event) =>
                  setCampaignForm((current) => ({ ...current, end_date: event.target.value }))
                }
              />
            </div>
            <div className="space-y-1.5 sm:col-span-2">
              <Label htmlFor="campaign_description">Description</Label>
              <Textarea
                id="campaign_description"
                rows={2}
                value={campaignForm.description}
                onChange={(event) =>
                  setCampaignForm((current) => ({ ...current, description: event.target.value }))
                }
              />
            </div>
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setCampaignOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={createCampaign.isPending}>
              {createCampaign.isPending ? "Creating…" : "Create campaign"}
            </Button>
          </div>
        </form>
      </Dialog>

      <Dialog
        open={leadOpen}
        onOpenChange={(value) => {
          setLeadOpen(value);
          setError(null);
        }}
        title="Add admission lead"
        description="Capture an enquiry and start the follow-up pipeline."
      >
        <form
          className="space-y-4"
          onSubmit={(event) => {
            event.preventDefault();
            setError(null);
            createLead.mutate();
          }}
        >
          {error && (
            <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
              {error}
            </div>
          )}
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label htmlFor="lead_student">Student name</Label>
              <Input
                id="lead_student"
                required
                value={leadForm.student_name}
                onChange={(event) =>
                  setLeadForm((current) => ({ ...current, student_name: event.target.value }))
                }
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="lead_parent">Parent name</Label>
              <Input
                id="lead_parent"
                required
                value={leadForm.parent_name}
                onChange={(event) =>
                  setLeadForm((current) => ({ ...current, parent_name: event.target.value }))
                }
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="lead_phone">Phone</Label>
              <Input
                id="lead_phone"
                required
                value={leadForm.phone}
                onChange={(event) =>
                  setLeadForm((current) => ({ ...current, phone: event.target.value }))
                }
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="lead_email">Email</Label>
              <Input
                id="lead_email"
                type="email"
                value={leadForm.email}
                onChange={(event) =>
                  setLeadForm((current) => ({ ...current, email: event.target.value }))
                }
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="lead_grade">Grade interested</Label>
              <Select
                id="lead_grade"
                value={leadForm.grade_interested}
                onChange={(event) =>
                  setLeadForm((current) => ({ ...current, grade_interested: event.target.value }))
                }
              >
                <option value="">Not specified</option>
                {classes.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.name}
                    {item.section ? ` · ${item.section}` : ""}
                  </option>
                ))}
              </Select>
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="lead_source">Source</Label>
              <Select
                id="lead_source"
                value={leadForm.source}
                onChange={(event) =>
                  setLeadForm((current) => ({ ...current, source: event.target.value }))
                }
              >
                {["website", "walk_in", "referral", "whatsapp", "phone", "social", "event"].map(
                  (source) => (
                    <option key={source} value={source}>
                      {titleCase(source)}
                    </option>
                  ),
                )}
              </Select>
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="lead_value">Estimated value</Label>
              <Input
                id="lead_value"
                type="number"
                min="0"
                step="0.01"
                value={leadForm.estimated_value}
                onChange={(event) =>
                  setLeadForm((current) => ({ ...current, estimated_value: event.target.value }))
                }
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="lead_campaign">Campaign</Label>
              <Select
                id="lead_campaign"
                value={leadForm.campaign_id}
                onChange={(event) =>
                  setLeadForm((current) => ({ ...current, campaign_id: event.target.value }))
                }
              >
                <option value="">No campaign</option>
                {campaigns.map((campaign) => (
                  <option key={campaign.id} value={campaign.id}>
                    {campaign.name}
                  </option>
                ))}
              </Select>
            </div>
            <div className="space-y-1.5 sm:col-span-2">
              <Label htmlFor="lead_notes">Notes</Label>
              <Textarea
                id="lead_notes"
                rows={2}
                value={leadForm.notes}
                onChange={(event) =>
                  setLeadForm((current) => ({ ...current, notes: event.target.value }))
                }
              />
            </div>
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setLeadOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={createLead.isPending}>
              {createLead.isPending ? "Saving…" : "Add lead"}
            </Button>
          </div>
        </form>
      </Dialog>
    </div>
  );
}
