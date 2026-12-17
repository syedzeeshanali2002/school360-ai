export interface User {
  id: string;
  email: string;
  full_name: string;
  phone: string | null;
  tenant_id: string | null;
  school_id: string | null;
  branch_id: string | null;
  role_code: string | null;
  is_super_admin: boolean;
  is_active: boolean;
  permissions: string[];
}

export interface MeResponse {
  user: User;
  tenant_name: string | null;
  school_name: string | null;
}

export interface TokenResponse {
  access_token: string;
  token_type?: string;
  expires_in: number;
}

export interface School {
  id: string;
  tenant_id: string;
  name: string;
  code: string;
  phone: string | null;
  email: string | null;
  address: string | null;
  timezone: string;
  currency: string;
}

export interface Branch {
  id: string;
  school_id: string;
  name: string;
  code: string;
  phone: string | null;
}

export interface AcademicYear {
  id: string;
  school_id: string;
  name: string;
  start_date: string;
  end_date: string;
  is_current: boolean;
}

export interface SchoolClass {
  id: string;
  school_id: string;
  branch_id: string;
  academic_year_id: string;
  name: string;
  section: string | null;
}

export interface Parent {
  id: string;
  full_name: string;
  email: string | null;
  phone: string | null;
  relationship?: string | null;
  is_primary?: boolean;
}

export interface Student {
  id: string;
  school_id: string;
  branch_id: string;
  class_id: string | null;
  admission_no: string;
  first_name: string;
  last_name: string;
  date_of_birth: string | null;
  gender: string | null;
  category: string | null;
  status: string;
  enrollment_date: string | null;
  address: string | null;
  notes: string | null;
  parents: Parent[];
}

export interface FeeComponent {
  id: string;
  school_id: string;
  name: string;
  code: string;
  is_recurring: boolean;
  is_active: boolean;
}

export interface FeeStructureItem {
  id: string;
  fee_component_id: string;
  amount: string;
  is_optional: boolean;
}

export interface FeeStructure {
  id: string;
  school_id: string;
  branch_id: string;
  academic_year_id: string;
  class_id: string | null;
  name: string;
  student_category: string | null;
  payment_schedule: string;
  status: string;
  is_active: boolean;
  items: FeeStructureItem[];
  installments: Array<{
    id: string;
    sequence: number;
    name: string;
    due_date: string;
    amount: string;
  }>;
  total_amount: string;
}

export interface FeeAssignment {
  id: string;
  student_id: string;
  fee_structure_id: string | null;
  academic_year_id: string;
  total_amount: string;
  discount_amount: string;
  scholarship_amount: string;
  waiver_amount: string;
  penalty_amount: string;
  net_payable: string;
  status: string;
  assigned_at: string;
}

export interface FeeInstallment {
  id: string;
  sequence: number;
  name: string;
  due_date: string;
  amount: string;
  late_fee: string;
  discount_amount: string;
  paid_amount: string;
  balance: string;
  status: string;
  reminders_paused?: boolean;
}

export interface StudentLedger {
  student_id: string;
  student_name: string;
  admission_no: string;
  academic_year_id: string | null;
  total_assigned: string;
  total_paid: string;
  total_balance: string;
  total_discount: string;
  total_scholarship: string;
  total_waiver: string;
  total_penalty: string;
  overdue_amount: string;
  installments: FeeInstallment[];
  payments: Array<{
    id: string;
    amount: string;
    method: string;
    status: string;
    receipt_no: string | null;
    paid_at: string | null;
  }>;
  adjustments: Array<Record<string, unknown>>;
  refunds: Array<Record<string, unknown>>;
}

export interface Allocation {
  id: string;
  fee_installment_id: string;
  amount: string;
}

export interface Payment {
  id: string;
  student_id: string;
  student_name?: string | null;
  amount: string;
  method: string;
  status: string;
  reference: string | null;
  receipt_no: string | null;
  gateway_order_id: string | null;
  gateway_payment_id: string | null;
  notes: string | null;
  paid_at: string | null;
  created_at: string;
  allocations: Allocation[];
  refunded_amount?: string;
  unallocated_amount?: string;
}

export interface Expense {
  id: string;
  school_id: string;
  branch_id: string;
  category_id: string | null;
  amount: string;
  expense_date: string;
  vendor: string | null;
  description: string | null;
  status: string;
  payment_date: string | null;
  created_at: string;
}

export interface Revenue {
  id: string;
  school_id: string;
  branch_id: string;
  category_id: string | null;
  amount: string;
  entry_date: string;
  source: string | null;
  description: string | null;
  status: string;
  created_at: string;
}

export interface Category {
  id: string;
  school_id: string;
  name: string;
  code: string;
  is_system: boolean;
}

export interface JournalLine {
  account_name: string;
  debit: string;
  credit: string;
}

export interface JournalEntry {
  id: string;
  entry_date: string;
  description: string;
  reference: string | null;
  source_type: string | null;
  source_id: string | null;
  status: string;
  lines: JournalLine[];
  total_debit: string;
  total_credit: string;
}

export interface Paginated<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export interface DashboardSummary {
  total_expected_fees: string;
  total_collected: string;
  outstanding_fees: string;
  total_expenses: string;
  other_revenue: string;
  operating_surplus: string;
  collection_percentage: number;
  overdue_fees: string;
  pending_payments: string;
  total_students: number;
  active_installments: number;
}

export interface SeriesPoint {
  label: string;
  value: number;
}

export interface DashboardCharts {
  monthly_revenue: SeriesPoint[];
  monthly_expenses: SeriesPoint[];
  fee_collection_trend: SeriesPoint[];
  outstanding_trend: SeriesPoint[];
  income_vs_expenses: Array<{ label: string; income: number; expense: number }>;
  branch_performance: Array<{
    branch_id: string;
    branch: string;
    expected: string;
    collected: string;
    outstanding: string;
  }>;
  class_collection: Array<Record<string, unknown>>;
  payment_method_distribution: SeriesPoint[];
}

export interface ReminderRule {
  id: string;
  school_id: string;
  name: string;
  reminder_type: string;
  timing_days: number;
  send_time: string;
  channel: string;
  template_id: string | null;
  is_active: boolean;
}

export interface WhatsAppTemplate {
  id: string;
  school_id: string;
  name: string;
  meta_template_name: string;
  language: string;
  category: string;
  body: string;
  variables: string[];
  status: string;
  is_active: boolean;
}

export interface NotificationLog {
  id: string;
  student_id: string | null;
  parent_id: string | null;
  installment_id: string | null;
  channel: string;
  recipient: string;
  status: string;
  error: string | null;
  scheduled_for: string | null;
  sent_at: string | null;
  attempts: number;
  created_at: string;
}

export interface AIArtifact {
  id: string;
  school_id: string;
  artifact_type: string;
  title: string | null;
  prompt: string | null;
  content: string | null;
  image_url: string | null;
  provider: string;
  status: string;
  created_at: string;
}

export interface Campaign {
  id: string;
  school_id: string;
  name: string;
  campaign_type: string;
  channel: string;
  status: string;
  start_date: string | null;
  end_date: string | null;
  budget: string;
  spend: string;
  target_audience: string | null;
  content: Record<string, unknown>;
  description: string | null;
  scheduled_for: string | null;
  created_at: string;
}

export interface Lead {
  id: string;
  school_id: string;
  branch_id: string | null;
  campaign_id: string | null;
  student_name: string;
  parent_name: string;
  phone: string;
  email: string | null;
  grade_interested: string | null;
  source: string;
  stage: string;
  estimated_value: string;
  notes: string | null;
  next_follow_up_at: string | null;
  converted_student_id: string | null;
  created_at: string;
}

export interface AskResponse {
  answer: string;
  intent: string;
  data: Record<string, unknown>;
  provider: string;
  suggested_follow_ups: string[];
}
