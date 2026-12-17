"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { UserPlus } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { useWorkspace } from "@/hooks/use-workspace";
import { ApiError, apiFetch } from "@/lib/api";
import type { Student } from "@/lib/types";

interface StudentForm {
  admission_no: string;
  first_name: string;
  last_name: string;
  class_id: string;
  date_of_birth: string;
  gender: string;
  category: string;
  address: string;
  parent_name: string;
  parent_phone: string;
  parent_email: string;
}

const emptyForm: StudentForm = {
  admission_no: "",
  first_name: "",
  last_name: "",
  class_id: "",
  date_of_birth: "",
  gender: "",
  category: "",
  address: "",
  parent_name: "",
  parent_phone: "",
  parent_email: "",
};

function nextAdmissionNo() {
  return `ADM-${new Date().getFullYear()}-${Math.floor(1000 + Math.random() * 9000)}`;
}

export function StudentDialog({
  open,
  onOpenChange,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
}) {
  const { schoolId, branchId, classes } = useWorkspace();
  const queryClient = useQueryClient();
  const [form, setForm] = useState<StudentForm>(() => ({
    ...emptyForm,
    admission_no: nextAdmissionNo(),
  }));
  const [error, setError] = useState<string | null>(null);

  const mutation = useMutation({
    mutationFn: () =>
      apiFetch<Student>("/students", {
        method: "POST",
        body: JSON.stringify({
          school_id: schoolId,
          branch_id: branchId,
          class_id: form.class_id || null,
          admission_no: form.admission_no.trim(),
          first_name: form.first_name.trim(),
          last_name: form.last_name.trim(),
          date_of_birth: form.date_of_birth || null,
          gender: form.gender || null,
          category: form.category.trim() || null,
          address: form.address.trim() || null,
          parents: form.parent_name.trim()
            ? [
                {
                  full_name: form.parent_name.trim(),
                  phone: form.parent_phone.trim() || null,
                  email: form.parent_email.trim() || null,
                  whatsapp_opted_in: true,
                },
              ]
            : [],
        }),
      }),
    onSuccess: () => {
      toast.success("Student added");
      void queryClient.invalidateQueries({ queryKey: ["students"] });
      void queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] });
      onOpenChange(false);
    },
    onError: (err) => {
      setError(err instanceof ApiError ? err.message : "Unable to add student");
    },
  });

  function update(key: keyof StudentForm, value: string) {
    setForm((current) => ({ ...current, [key]: value }));
  }

  return (
    <Dialog
      open={open}
      onOpenChange={onOpenChange}
      title="Add student"
      description="Create the student profile and optionally add a guardian."
    >
      <form
        className="space-y-5"
        onSubmit={(event) => {
          event.preventDefault();
          setError(null);
          mutation.mutate();
        }}
      >
        {error && (
          <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
            {error}
          </div>
        )}

        <div className="grid gap-4 sm:grid-cols-2">
          <div className="space-y-1.5 sm:col-span-2">
            <Label htmlFor="admission_no">Admission number</Label>
            <Input
              id="admission_no"
              required
              value={form.admission_no}
              onChange={(event) => update("admission_no", event.target.value)}
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="first_name">First name</Label>
            <Input
              id="first_name"
              required
              value={form.first_name}
              onChange={(event) => update("first_name", event.target.value)}
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="last_name">Last name</Label>
            <Input
              id="last_name"
              required
              value={form.last_name}
              onChange={(event) => update("last_name", event.target.value)}
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="class_id">Class</Label>
            <Select
              id="class_id"
              value={form.class_id}
              onChange={(event) => update("class_id", event.target.value)}
            >
              <option value="">Unassigned</option>
              {classes.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.name}
                  {item.section ? ` · ${item.section}` : ""}
                </option>
              ))}
            </Select>
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="gender">Gender</Label>
            <Select
              id="gender"
              value={form.gender}
              onChange={(event) => update("gender", event.target.value)}
            >
              <option value="">Prefer not to say</option>
              <option value="male">Male</option>
              <option value="female">Female</option>
              <option value="other">Other</option>
            </Select>
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="date_of_birth">Date of birth</Label>
            <Input
              id="date_of_birth"
              type="date"
              value={form.date_of_birth}
              onChange={(event) => update("date_of_birth", event.target.value)}
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="category">Category</Label>
            <Input
              id="category"
              placeholder="General / OBC / Scholarship"
              value={form.category}
              onChange={(event) => update("category", event.target.value)}
            />
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-slate-50/60 p-4">
          <p className="mb-3 text-sm font-semibold text-slate-800">Guardian (optional)</p>
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5 sm:col-span-2">
              <Label htmlFor="parent_name">Full name</Label>
              <Input
                id="parent_name"
                placeholder="Guardian name"
                value={form.parent_name}
                onChange={(event) => update("parent_name", event.target.value)}
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="parent_phone">WhatsApp phone</Label>
              <Input
                id="parent_phone"
                placeholder="+91…"
                value={form.parent_phone}
                onChange={(event) => update("parent_phone", event.target.value)}
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="parent_email">Email</Label>
              <Input
                id="parent_email"
                type="email"
                placeholder="guardian@email.com"
                value={form.parent_email}
                onChange={(event) => update("parent_email", event.target.value)}
              />
            </div>
          </div>
        </div>

        <div className="flex justify-end gap-2">
          <Button type="button" variant="secondary" onClick={() => onOpenChange(false)}>
            Cancel
          </Button>
          <Button type="submit" disabled={mutation.isPending || !schoolId || !branchId}>
            <UserPlus className="h-4 w-4" />
            {mutation.isPending ? "Saving…" : "Add student"}
          </Button>
        </div>
      </form>
    </Dialog>
  );
}
