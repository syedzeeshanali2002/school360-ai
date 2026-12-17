"use client";

import { useQuery } from "@tanstack/react-query";
import {
  createContext,
  useContext,
  useMemo,
  useState,
  type ReactNode,
} from "react";

import { apiFetch } from "@/lib/api";
import type { AcademicYear, Branch, School, SchoolClass } from "@/lib/types";

interface WorkspaceValue {
  schools: School[];
  branches: Branch[];
  years: AcademicYear[];
  classes: SchoolClass[];
  schoolId: string | null;
  branchId: string | null;
  academicYearId: string | null;
  school: School | null;
  branch: Branch | null;
  year: AcademicYear | null;
  setSchoolId: (id: string) => void;
  setBranchId: (id: string) => void;
  setAcademicYearId: (id: string) => void;
  isLoading: boolean;
}

const WorkspaceContext = createContext<WorkspaceValue | null>(null);

export function WorkspaceProvider({ children }: { children: ReactNode }) {
  const [selectedSchoolId, setSelectedSchoolId] = useState<string | null>(null);
  const [selectedBranchId, setSelectedBranchId] = useState<string | null>(null);
  const [selectedYearId, setSelectedYearId] = useState<string | null>(null);

  const schoolsQuery = useQuery({
    queryKey: ["schools"],
    queryFn: () => apiFetch<School[]>("/schools"),
  });

  const schools = useMemo(() => schoolsQuery.data ?? [], [schoolsQuery.data]);
  const schoolId =
    selectedSchoolId && schools.some((item) => item.id === selectedSchoolId)
      ? selectedSchoolId
      : (schools[0]?.id ?? null);

  const branchesQuery = useQuery({
    queryKey: ["branches", schoolId],
    enabled: Boolean(schoolId),
    queryFn: () => apiFetch<Branch[]>(`/branches?school_id=${schoolId}`),
  });

  const yearsQuery = useQuery({
    queryKey: ["academic-years", schoolId],
    enabled: Boolean(schoolId),
    queryFn: () => apiFetch<AcademicYear[]>(`/academic-years?school_id=${schoolId}`),
  });

  const branches = useMemo(() => branchesQuery.data ?? [], [branchesQuery.data]);
  const branchId =
    selectedBranchId && branches.some((item) => item.id === selectedBranchId)
      ? selectedBranchId
      : (branches[0]?.id ?? null);

  const years = useMemo(() => yearsQuery.data ?? [], [yearsQuery.data]);
  const academicYearId =
    selectedYearId && years.some((item) => item.id === selectedYearId)
      ? selectedYearId
      : ((years.find((item) => item.is_current) ?? years[0])?.id ?? null);

  const classesQuery = useQuery({
    queryKey: ["classes", schoolId, branchId, academicYearId],
    enabled: Boolean(schoolId),
    queryFn: () => {
      const params = new URLSearchParams();
      if (schoolId) params.set("school_id", schoolId);
      if (branchId) params.set("branch_id", branchId);
      if (academicYearId) params.set("academic_year_id", academicYearId);
      return apiFetch<SchoolClass[]>(`/classes?${params.toString()}`);
    },
  });

  const classes = useMemo(() => classesQuery.data ?? [], [classesQuery.data]);

  const value = useMemo<WorkspaceValue>(() => {
    const school = schools.find((item) => item.id === schoolId) ?? null;
    const branch = branches.find((item) => item.id === branchId) ?? null;
    const year = years.find((item) => item.id === academicYearId) ?? null;
    return {
      schools,
      branches,
      years,
      classes,
      schoolId,
      branchId,
      academicYearId,
      school,
      branch,
      year,
      setSchoolId: (id: string) => {
        setSelectedSchoolId(id);
        setSelectedBranchId(null);
        setSelectedYearId(null);
      },
      setBranchId: setSelectedBranchId,
      setAcademicYearId: setSelectedYearId,
      isLoading:
        schoolsQuery.isLoading ||
        branchesQuery.isLoading ||
        yearsQuery.isLoading ||
        classesQuery.isLoading,
    };
  }, [
    schools,
    branches,
    years,
    classes,
    schoolId,
    branchId,
    academicYearId,
    schoolsQuery.isLoading,
    branchesQuery.isLoading,
    yearsQuery.isLoading,
    classesQuery.isLoading,
  ]);

  return <WorkspaceContext.Provider value={value}>{children}</WorkspaceContext.Provider>;
}

export function useWorkspace() {
  const context = useContext(WorkspaceContext);
  if (!context) throw new Error("useWorkspace must be used inside WorkspaceProvider");
  return context;
}
