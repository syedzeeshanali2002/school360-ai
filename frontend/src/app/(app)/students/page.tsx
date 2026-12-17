"use client";

import { useQuery } from "@tanstack/react-query";
import { ExternalLink, Search, UserPlus, Users } from "lucide-react";
import Link from "next/link";
import { useMemo, useState } from "react";

import { Pagination } from "@/components/app/pagination";
import { StudentDialog } from "@/components/app/student-dialog";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { Table, TBody, TD, TH, THead, TR } from "@/components/ui/table";
import { useWorkspace } from "@/hooks/use-workspace";
import { apiFetch } from "@/lib/api";
import type { Paginated, Student } from "@/lib/types";
import { qs, titleCase } from "@/lib/utils";

export default function StudentsPage() {
  const { schoolId, branchId, classes, isLoading } = useWorkspace();
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [classId, setClassId] = useState("");
  const [page, setPage] = useState(1);
  const [dialogOpen, setDialogOpen] = useState(false);

  const classMap = useMemo(() => {
    const map = new Map<string, string>();
    for (const item of classes) {
      map.set(item.id, `${item.name}${item.section ? ` · ${item.section}` : ""}`);
    }
    return map;
  }, [classes]);

  const studentsQuery = useQuery({
    queryKey: ["students", { schoolId, branchId, search, status, classId, page }],
    enabled: !isLoading && Boolean(schoolId),
    queryFn: () =>
      apiFetch<Paginated<Student>>(
        `/students${qs({
          page,
          page_size: 20,
          search: search.trim() || undefined,
          school_id: schoolId,
          branch_id: branchId,
          class_id: classId || undefined,
          status: status || undefined,
        })}`,
      ),
  });

  const data = studentsQuery.data;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold tracking-tight text-slate-900">Student directory</h2>
          <p className="text-sm text-slate-500">
            {data?.total ?? 0} students in this view
          </p>
        </div>
        <Button onClick={() => setDialogOpen(true)}>
          <UserPlus className="h-4 w-4" /> Add student
        </Button>
      </div>

      <Card>
        <div className="flex flex-wrap items-center gap-2 border-b border-slate-100 p-4">
          <div className="relative min-w-[220px] flex-1">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <Input
              aria-label="Search students"
              placeholder="Search by name or admission number"
              className="pl-9"
              value={search}
              onChange={(event) => {
                setSearch(event.target.value);
                setPage(1);
              }}
            />
          </div>
          <Select
            aria-label="Filter by class"
            value={classId}
            onChange={(event) => {
              setClassId(event.target.value);
              setPage(1);
            }}
            className="w-44"
          >
            <option value="">All classes</option>
            {classes.map((item) => (
              <option key={item.id} value={item.id}>
                {item.name}
                {item.section ? ` · ${item.section}` : ""}
              </option>
            ))}
          </Select>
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
            <option value="active">Active</option>
            <option value="inactive">Inactive</option>
            <option value="graduated">Graduated</option>
            <option value="left">Left</option>
          </Select>
        </div>

        {studentsQuery.isLoading ? (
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
                  <TH>Student</TH>
                  <TH>Class</TH>
                  <TH>Guardians</TH>
                  <TH>Status</TH>
                  <TH className="text-right">Actions</TH>
                </TR>
              </THead>
              <TBody>
                {data.items.map((student) => {
                  const primary = student.parents.find((parent) => parent.is_primary) ?? student.parents[0];
                  return (
                    <TR key={student.id}>
                      <TD>
                        <p className="font-semibold text-slate-800">
                          {student.first_name} {student.last_name}
                        </p>
                        <p className="text-xs text-slate-400">{student.admission_no}</p>
                      </TD>
                      <TD>
                        {student.class_id ? (
                          classMap.get(student.class_id) ?? "Assigned"
                        ) : (
                          <span className="text-slate-400">Unassigned</span>
                        )}
                      </TD>
                      <TD>
                        {primary ? (
                          <div>
                            <p className="text-slate-700">{primary.full_name}</p>
                            <p className="text-xs text-slate-400">
                              {primary.phone ?? primary.email ?? "No contact"}
                            </p>
                          </div>
                        ) : (
                          <span className="text-slate-400">No guardian</span>
                        )}
                      </TD>
                      <TD>
                        <Badge tone={student.status} />
                      </TD>
                      <TD className="text-right">
                        <Link href={`/students/${student.id}`}>
                          <Button variant="ghost" size="sm">
                            View <ExternalLink className="h-3.5 w-3.5" />
                          </Button>
                        </Link>
                      </TD>
                    </TR>
                  );
                })}
              </TBody>
            </Table>
            <Pagination
              page={data.page}
              pages={data.pages}
              total={data.total}
              onPage={setPage}
            />
          </>
        ) : (
          <EmptyState
            icon={Users}
            title="No students found"
            description="Add a student or clear your filters to get started."
            action={
              <Button size="sm" onClick={() => setDialogOpen(true)}>
                <UserPlus className="h-4 w-4" /> Add student
              </Button>
            }
          />
        )}
      </Card>

      <p className="text-xs text-slate-400">
        Statuses: {titleCase("active")} students are included in fee analytics by default.
      </p>

      {dialogOpen && <StudentDialog open onOpenChange={setDialogOpen} />}
    </div>
  );
}
