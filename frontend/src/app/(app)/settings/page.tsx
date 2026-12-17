"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Building2,
  CalendarDays,
  GraduationCap,
  Layers,
  LogOut,
  Plus,
  ShieldCheck,
  UserPlus,
  Users,
  Webhook,
} from "lucide-react";
import { useState } from "react";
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
import { useAuth } from "@/lib/auth";
import type { User } from "@/lib/types";
import { formatDate, qs, titleCase } from "@/lib/utils";

interface RoleInfo {
  code: string;
  name: string;
  permissions: string[];
}

type DialogKind = "member" | "class" | "year" | null;

export default function SettingsPage() {
  const { user, tenantName, schoolName, logout, hasPermission } = useAuth();
  const {
    school,
    schoolId,
    branchId,
    academicYearId,
    branches,
    years,
    classes,
  } = useWorkspace();
  const queryClient = useQueryClient();
  const [dialog, setDialog] = useState<DialogKind>(null);
  const [error, setError] = useState<string | null>(null);

  const [memberForm, setMemberForm] = useState({
    full_name: "",
    email: "",
    phone: "",
    password: "",
    role_code: "accountant",
  });
  const [classForm, setClassForm] = useState({ name: "", section: "", capacity: "" });
  const [yearForm, setYearForm] = useState({
    name: "",
    start_date: "",
    end_date: "",
    is_current: false,
  });

  const canManageUsers = hasPermission("user:write");

  const usersQuery = useQuery({
    queryKey: ["users"],
    enabled: canManageUsers,
    queryFn: () => apiFetch<User[]>("/users"),
  });

  const rolesQuery = useQuery({
    queryKey: ["roles"],
    enabled: canManageUsers,
    queryFn: () => apiFetch<RoleInfo[]>("/roles"),
  });

  const createMember = useMutation({
    mutationFn: () =>
      apiFetch<User>("/users", {
        method: "POST",
        body: JSON.stringify({
          full_name: memberForm.full_name.trim(),
          email: memberForm.email.trim(),
          phone: memberForm.phone.trim() || null,
          password: memberForm.password,
          role_code: memberForm.role_code,
          school_id: schoolId,
          branch_id: branchId,
        }),
      }),
    onSuccess: () => {
      toast.success("Team member added");
      setDialog(null);
      setMemberForm({ full_name: "", email: "", phone: "", password: "", role_code: "accountant" });
      void queryClient.invalidateQueries({ queryKey: ["users"] });
    },
    onError: (err) =>
      setError(err instanceof ApiError ? err.message : "Unable to add member"),
  });

  const toggleMember = useMutation({
    mutationFn: (member: User) =>
      apiFetch(`/users/${member.id}`, {
        method: "PATCH",
        body: JSON.stringify({ is_active: !member.is_active }),
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["users"] });
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Unable to update member"),
  });

  const createClass = useMutation({
    mutationFn: () =>
      apiFetch("/classes", {
        method: "POST",
        body: JSON.stringify({
          school_id: schoolId,
          branch_id: branchId,
          academic_year_id: academicYearId,
          name: classForm.name.trim(),
          section: classForm.section.trim() || null,
          capacity: classForm.capacity ? Number(classForm.capacity) : null,
        }),
      }),
    onSuccess: () => {
      toast.success("Class created");
      setDialog(null);
      setClassForm({ name: "", section: "", capacity: "" });
      void queryClient.invalidateQueries({ queryKey: ["classes"] });
    },
    onError: (err) =>
      setError(err instanceof ApiError ? err.message : "Unable to create class"),
  });

  const createYear = useMutation({
    mutationFn: () =>
      apiFetch("/academic-years", {
        method: "POST",
        body: JSON.stringify({
          school_id: schoolId,
          name: yearForm.name.trim(),
          start_date: yearForm.start_date,
          end_date: yearForm.end_date,
          is_current: yearForm.is_current,
        }),
      }),
    onSuccess: () => {
      toast.success("Academic year created");
      setDialog(null);
      setYearForm({ name: "", start_date: "", end_date: "", is_current: false });
      void queryClient.invalidateQueries({ queryKey: ["academic-years"] });
    },
    onError: (err) =>
      setError(err instanceof ApiError ? err.message : "Unable to create academic year"),
  });

  const users = usersQuery.data ?? [];
  const roles = rolesQuery.data ?? [];

  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-xl font-bold tracking-tight text-slate-900">Settings</h2>
        <p className="text-sm text-slate-500">
          Manage your school, academic structure, team and integrations.
        </p>
      </div>

      <div className="grid gap-5 lg:grid-cols-2">
        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="flex items-center gap-2">
              <Building2 className="h-4 w-4 text-brand-600" /> School profile
            </CardTitle>
            <CardDescription>Workspace identity and locale</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3 pt-0 text-sm">
            <div className="flex justify-between gap-3">
              <span className="text-slate-500">Organisation</span>
              <span className="font-medium text-slate-800">{tenantName ?? "—"}</span>
            </div>
            <div className="flex justify-between gap-3">
              <span className="text-slate-500">School</span>
              <span className="font-medium text-slate-800">{school?.name ?? schoolName ?? "—"}</span>
            </div>
            <div className="flex justify-between gap-3">
              <span className="text-slate-500">Code</span>
              <span className="font-medium text-slate-800">{school?.code ?? "—"}</span>
            </div>
            <div className="flex justify-between gap-3">
              <span className="text-slate-500">Timezone</span>
              <span className="font-medium text-slate-800">{school?.timezone ?? "Asia/Kolkata"}</span>
            </div>
            <div className="flex justify-between gap-3">
              <span className="text-slate-500">Currency</span>
              <span className="font-medium text-slate-800">{school?.currency ?? "INR"}</span>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="flex items-center gap-2">
              <ShieldCheck className="h-4 w-4 text-emerald-600" /> Your account
            </CardTitle>
            <CardDescription>Signed-in identity and access</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3 pt-0 text-sm">
            <div className="flex justify-between gap-3">
              <span className="text-slate-500">Name</span>
              <span className="font-medium text-slate-800">{user?.full_name}</span>
            </div>
            <div className="flex justify-between gap-3">
              <span className="text-slate-500">Email</span>
              <span className="font-medium text-slate-800">{user?.email}</span>
            </div>
            <div className="flex justify-between gap-3">
              <span className="text-slate-500">Role</span>
              <Badge tone="active" dot={false}>
                {titleCase(user?.role_code ?? "member")}
              </Badge>
            </div>
            <div className="flex justify-between gap-3">
              <span className="text-slate-500">Permissions</span>
              <span className="font-medium text-slate-800">
                {user?.is_super_admin ? "All" : user?.permissions.length ?? 0}
              </span>
            </div>
            <Button variant="secondary" className="w-full" onClick={() => void logout()}>
              <LogOut className="h-4 w-4" /> Sign out
            </Button>
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader className="flex-row flex-wrap items-center justify-between gap-3 pb-3">
          <div>
            <CardTitle className="flex items-center gap-2">
              <Users className="h-4 w-4 text-brand-600" /> Team
            </CardTitle>
            <CardDescription>Invite staff and control their roles</CardDescription>
          </div>
          {canManageUsers && (
            <Button size="sm" onClick={() => { setError(null); setDialog("member"); }}>
              <UserPlus className="h-3.5 w-3.5" /> Add member
            </Button>
          )}
        </CardHeader>
        <CardContent className="p-0">
          {!canManageUsers ? (
            <EmptyState
              icon={ShieldCheck}
              title="You don't have access to team management"
              description="Ask a school owner or principal to manage staff accounts."
            />
          ) : usersQuery.isLoading ? (
            <div className="space-y-2 p-4">
              {Array.from({ length: 4 }).map((_, index) => (
                <Skeleton key={index} className="h-11" />
              ))}
            </div>
          ) : users.length > 0 ? (
            <Table>
              <THead>
                <TR>
                  <TH>Member</TH>
                  <TH>Role</TH>
                  <TH>Status</TH>
                  <TH className="text-right">Actions</TH>
                </TR>
              </THead>
              <TBody>
                {users.map((member) => (
                  <TR key={member.id}>
                    <TD>
                      <p className="font-semibold text-slate-800">{member.full_name}</p>
                      <p className="text-xs text-slate-400">{member.email}</p>
                    </TD>
                    <TD>{titleCase(member.role_code ?? "member")}</TD>
                    <TD>
                      <Badge tone={member.is_active ? "active" : "inactive"} />
                    </TD>
                    <TD className="text-right">
                      {member.id !== user?.id && (
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => toggleMember.mutate(member)}
                        >
                          {member.is_active ? "Deactivate" : "Activate"}
                        </Button>
                      )}
                    </TD>
                  </TR>
                ))}
              </TBody>
            </Table>
          ) : (
            <EmptyState
              icon={Users}
              title="No team members yet"
              description="Invite your accountant or admissions manager."
            />
          )}
        </CardContent>
      </Card>

      <div className="grid gap-5 lg:grid-cols-2">
        <Card>
          <CardHeader className="flex-row items-center justify-between pb-3">
            <div>
              <CardTitle className="flex items-center gap-2">
                <CalendarDays className="h-4 w-4 text-brand-600" /> Academic years
              </CardTitle>
              <CardDescription>Session windows for fees and reporting</CardDescription>
            </div>
            <Button
              size="sm"
              variant="secondary"
              onClick={() => {
                setError(null);
                setDialog("year");
              }}
            >
              <Plus className="h-3.5 w-3.5" /> Add
            </Button>
          </CardHeader>
          <CardContent className="space-y-2 pt-0">
            {years.length > 0 ? (
              years.map((year) => (
                <div
                  key={year.id}
                  className="flex items-center justify-between rounded-xl border border-slate-200 px-3 py-2.5"
                >
                  <div>
                    <p className="text-sm font-semibold text-slate-800">{year.name}</p>
                    <p className="text-xs text-slate-500">
                      {formatDate(year.start_date)} – {formatDate(year.end_date)}
                    </p>
                  </div>
                  {year.is_current && <Badge tone="active" dot={false}>Current</Badge>}
                </div>
              ))
            ) : (
              <p className="text-sm text-slate-500">No academic years yet.</p>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex-row items-center justify-between pb-3">
            <div>
              <CardTitle className="flex items-center gap-2">
                <Layers className="h-4 w-4 text-brand-600" /> Classes
              </CardTitle>
              <CardDescription>Bring your grades and sections in</CardDescription>
            </div>
            <Button
              size="sm"
              variant="secondary"
              disabled={!academicYearId || !branchId}
              onClick={() => {
                setError(null);
                setDialog("class");
              }}
            >
              <Plus className="h-3.5 w-3.5" /> Add
            </Button>
          </CardHeader>
          <CardContent className="pt-0">
            {classes.length > 0 ? (
              <div className="flex flex-wrap gap-2">
                {classes.map((item) => (
                  <span
                    key={item.id}
                    className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700"
                  >
                    <GraduationCap className="h-3 w-3 text-brand-500" />
                    {item.name}
                    {item.section ? ` · ${item.section}` : ""}
                  </span>
                ))}
              </div>
            ) : (
              <p className="text-sm text-slate-500">
                No classes for the selected year and branch yet.
              </p>
            )}
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="flex items-center gap-2">
            <Webhook className="h-4 w-4 text-brand-600" /> Integrations
          </CardTitle>
          <CardDescription>
            Provider credentials are configured server-side in the backend environment.
          </CardDescription>
        </CardHeader>
        <CardContent className="grid gap-3 pt-0 sm:grid-cols-2 lg:grid-cols-4">
          {[
            { name: "WhatsApp Cloud API", detail: "Reminders & templates", tone: "smartphone" },
            { name: "Razorpay", detail: "Online fee payments", tone: "card" },
            { name: "OpenAI", detail: "Assistant & marketing", tone: "ai" },
            { name: "Object storage", detail: "Receipts & posters", tone: "storage" },
          ].map((integration) => (
            <div key={integration.name} className="rounded-2xl border border-slate-200 p-4">
              <p className="text-sm font-semibold text-slate-800">{integration.name}</p>
              <p className="mt-0.5 text-xs text-slate-500">{integration.detail}</p>
              <p className="mt-2 text-[11px] font-semibold uppercase tracking-wide text-emerald-600">
                Configured via server
              </p>
            </div>
          ))}
        </CardContent>
      </Card>

      <div className="rounded-2xl border border-slate-200 bg-slate-50 p-4 text-xs text-slate-500">
        Signed in as {user?.email} · {branches.length} branch(es) · {classes.length} class(es) in
        view. Data is scoped by tenant and branch automatically.
      </div>

      <Dialog
        open={dialog === "member"}
        onOpenChange={(value) => {
          if (!value) setDialog(null);
          setError(null);
        }}
        title="Add team member"
        description="They can sign in immediately with this password."
      >
        <form
          className="space-y-4"
          onSubmit={(event) => {
            event.preventDefault();
            setError(null);
            createMember.mutate();
          }}
        >
          {error && (
            <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
              {error}
            </div>
          )}
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5 sm:col-span-2">
              <Label htmlFor="member_name">Full name</Label>
              <Input
                id="member_name"
                required
                value={memberForm.full_name}
                onChange={(event) =>
                  setMemberForm((current) => ({ ...current, full_name: event.target.value }))
                }
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="member_email">Email</Label>
              <Input
                id="member_email"
                type="email"
                required
                value={memberForm.email}
                onChange={(event) =>
                  setMemberForm((current) => ({ ...current, email: event.target.value }))
                }
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="member_phone">Phone</Label>
              <Input
                id="member_phone"
                value={memberForm.phone}
                onChange={(event) =>
                  setMemberForm((current) => ({ ...current, phone: event.target.value }))
                }
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="member_password">Temporary password</Label>
              <Input
                id="member_password"
                type="password"
                required
                minLength={8}
                value={memberForm.password}
                onChange={(event) =>
                  setMemberForm((current) => ({ ...current, password: event.target.value }))
                }
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="member_role">Role</Label>
              <Select
                id="member_role"
                value={memberForm.role_code}
                onChange={(event) =>
                  setMemberForm((current) => ({ ...current, role_code: event.target.value }))
                }
              >
                {(roles.length > 0
                  ? roles
                  : [
                      { code: "accountant", name: "Accountant" },
                      { code: "principal", name: "Principal" },
                      { code: "admissions_manager", name: "Admissions Manager" },
                      { code: "marketing_manager", name: "Marketing Manager" },
                      { code: "teacher", name: "Teacher" },
                    ]
                )
                  .filter((role) => role.code !== "super_admin" && role.code !== "school_owner")
                  .map((role) => (
                    <option key={role.code} value={role.code}>
                      {role.name}
                    </option>
                  ))}
              </Select>
            </div>
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setDialog(null)}>
              Cancel
            </Button>
            <Button type="submit" disabled={createMember.isPending}>
              {createMember.isPending ? "Adding…" : "Add member"}
            </Button>
          </div>
        </form>
      </Dialog>

      <Dialog
        open={dialog === "class"}
        onOpenChange={(value) => {
          if (!value) setDialog(null);
          setError(null);
        }}
        title="Add class"
        description="Classes appear in student and fee forms immediately."
      >
        <form
          className="space-y-4"
          onSubmit={(event) => {
            event.preventDefault();
            setError(null);
            createClass.mutate();
          }}
        >
          {error && (
            <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
              {error}
            </div>
          )}
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label htmlFor="class_name">Name</Label>
              <Input
                id="class_name"
                required
                placeholder="Grade 5"
                value={classForm.name}
                onChange={(event) =>
                  setClassForm((current) => ({ ...current, name: event.target.value }))
                }
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="class_section">Section</Label>
              <Input
                id="class_section"
                placeholder="A"
                value={classForm.section}
                onChange={(event) =>
                  setClassForm((current) => ({ ...current, section: event.target.value }))
                }
              />
            </div>
            <div className="space-y-1.5 sm:col-span-2">
              <Label htmlFor="class_capacity">Capacity</Label>
              <Input
                id="class_capacity"
                type="number"
                min="1"
                value={classForm.capacity}
                onChange={(event) =>
                  setClassForm((current) => ({ ...current, capacity: event.target.value }))
                }
              />
            </div>
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setDialog(null)}>
              Cancel
            </Button>
            <Button type="submit" disabled={createClass.isPending || !academicYearId || !branchId}>
              {createClass.isPending ? "Creating…" : "Create class"}
            </Button>
          </div>
        </form>
      </Dialog>

      <Dialog
        open={dialog === "year"}
        onOpenChange={(value) => {
          if (!value) setDialog(null);
          setError(null);
        }}
        title="Add academic year"
        description="Set the session dates; mark it current to make it the default."
      >
        <form
          className="space-y-4"
          onSubmit={(event) => {
            event.preventDefault();
            setError(null);
            createYear.mutate();
          }}
        >
          {error && (
            <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
              {error}
            </div>
          )}
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5 sm:col-span-2">
              <Label htmlFor="year_name">Name</Label>
              <Input
                id="year_name"
                required
                placeholder="2026-27"
                value={yearForm.name}
                onChange={(event) =>
                  setYearForm((current) => ({ ...current, name: event.target.value }))
                }
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="year_start">Start date</Label>
              <Input
                id="year_start"
                type="date"
                required
                value={yearForm.start_date}
                onChange={(event) =>
                  setYearForm((current) => ({ ...current, start_date: event.target.value }))
                }
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="year_end">End date</Label>
              <Input
                id="year_end"
                type="date"
                required
                value={yearForm.end_date}
                onChange={(event) =>
                  setYearForm((current) => ({ ...current, end_date: event.target.value }))
                }
              />
            </div>
          </div>
          <label className="flex items-center gap-2 text-sm text-slate-600">
            <input
              type="checkbox"
              checked={yearForm.is_current}
              onChange={(event) =>
                setYearForm((current) => ({ ...current, is_current: event.target.checked }))
              }
              className="h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
            />
            Mark as current academic year
          </label>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setDialog(null)}>
              Cancel
            </Button>
            <Button type="submit" disabled={createYear.isPending}>
              {createYear.isPending ? "Creating…" : "Create year"}
            </Button>
          </div>
        </form>
      </Dialog>
    </div>
  );
}
