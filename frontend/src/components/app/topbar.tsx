"use client";

import { CalendarDays, LogOut, Menu } from "lucide-react";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";

import { useWorkspace } from "@/hooks/use-workspace";
import { useAuth } from "@/lib/auth";
import { Button } from "@/components/ui/button";
import { Select } from "@/components/ui/select";
import { initials } from "@/lib/utils";

const titles: Array<{ match: (path: string) => boolean; title: string; subtitle: string }> = [
  { match: (p) => p === "/dashboard", title: "Dashboard", subtitle: "Live financial health of your school" },
  { match: (p) => p.startsWith("/students"), title: "Students", subtitle: "Enrolment, guardians and ledgers" },
  { match: (p) => p.startsWith("/fees"), title: "Fee structures", subtitle: "Assign and track fee plans" },
  { match: (p) => p.startsWith("/payments"), title: "Payments", subtitle: "Collections, receipts and refunds" },
  { match: (p) => p.startsWith("/finance"), title: "Finance", subtitle: "Expenses, revenue and books" },
  { match: (p) => p.startsWith("/reminders"), title: "Reminders", subtitle: "Automated WhatsApp follow-ups" },
  { match: (p) => p.startsWith("/assistant"), title: "AI assistant", subtitle: "Ask questions about your finances" },
  { match: (p) => p.startsWith("/marketing"), title: "Marketing", subtitle: "Campaigns, leads and admissions" },
  { match: (p) => p.startsWith("/settings"), title: "Settings", subtitle: "School, team and integrations" },
];

export function Topbar({
  onMenu,
  actions,
}: {
  onMenu: () => void;
  actions?: ReactNode;
}) {
  const pathname = usePathname();
  const { user, logout } = useAuth();
  const {
    schools,
    branches,
    years,
    schoolId,
    branchId,
    academicYearId,
    setSchoolId,
    setBranchId,
    setAcademicYearId,
  } = useWorkspace();

  const heading =
    titles.find((item) => item.match(pathname)) ?? titles[0];

  return (
    <header className="sticky top-0 z-20 border-b border-slate-200/80 bg-white/85 backdrop-blur-xl">
      <div className="flex flex-wrap items-center gap-3 px-4 py-3 sm:px-6 lg:px-8">
        <button
          type="button"
          onClick={onMenu}
          className="rounded-xl border border-slate-200 p-2 text-slate-600 hover:bg-slate-50 lg:hidden"
        >
          <Menu className="h-5 w-5" />
        </button>
        <div className="min-w-0 flex-1">
          <h1 className="truncate text-lg font-semibold tracking-tight text-slate-900">
            {heading.title}
          </h1>
          <p className="hidden truncate text-xs text-slate-500 sm:block">{heading.subtitle}</p>
        </div>

        <div className="hidden items-center gap-2 xl:flex">
          {schools.length > 1 && (
            <Select
              aria-label="School"
              value={schoolId ?? ""}
              onChange={(event) => setSchoolId(event.target.value)}
              className="h-9 w-40 text-xs"
            >
              {schools.map((school) => (
                <option key={school.id} value={school.id}>
                  {school.name}
                </option>
              ))}
            </Select>
          )}
          {branches.length > 1 && (
            <Select
              aria-label="Branch"
              value={branchId ?? ""}
              onChange={(event) => setBranchId(event.target.value)}
              className="h-9 w-36 text-xs"
            >
              {branches.map((branch) => (
                <option key={branch.id} value={branch.id}>
                  {branch.name}
                </option>
              ))}
            </Select>
          )}
          {years.length > 1 && (
            <div className="relative">
              <CalendarDays className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
              <Select
                aria-label="Academic year"
                value={academicYearId ?? ""}
                onChange={(event) => setAcademicYearId(event.target.value)}
                className="h-9 w-32 pl-8 text-xs"
              >
                {years.map((year) => (
                  <option key={year.id} value={year.id}>
                    {year.name}
                  </option>
                ))}
              </Select>
            </div>
          )}
        </div>

        {actions}

        <div className="hidden items-center gap-2 rounded-full border border-slate-200 bg-white py-1 pl-1 pr-3 sm:flex">
          <span className="flex h-7 w-7 items-center justify-center rounded-full bg-brand-100 text-[11px] font-bold text-brand-700">
            {initials(user?.full_name)}
          </span>
          <span className="max-w-[140px] truncate text-xs font-medium text-slate-700">
            {user?.full_name}
          </span>
        </div>

        <Button
          variant="ghost"
          size="icon"
          aria-label="Sign out"
          title="Sign out"
          onClick={() => void logout()}
        >
          <LogOut className="h-4 w-4" />
        </Button>
      </div>
    </header>
  );
}
