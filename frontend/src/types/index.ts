export interface User {
  id: number;
  full_name: string;
  email: string;
  role: 'admin' | 'coordinator' | string;
  college_id: number;
  college_name: string;
  department: string;
  is_active: boolean;
  last_login_at?: string | null;
  created_at: string;
}

export interface Faculty {
  id: number;
  college_id: number;
  name: string;
  email?: string | null;
  department: string;
  subject_expertise: string[];
  availability: string[];
  notes?: string | null;
  is_active: boolean;
  assigned_lectures_count: number;
  created_at: string;
  updated_at: string;
}

export interface ClassGroup {
  id: number;
  college_id: number;
  name: string;
  year: string;
  division: string;
  department: string;
  student_count: number;
  group_info?: string | null;
  is_active: boolean;
  assigned_lectures_count: number;
  created_at: string;
  updated_at: string;
}

export interface Room {
  id: number;
  college_id: number;
  room_number: string;
  room_type: 'classroom' | 'lab';
  capacity: number;
  availability: string[];
  equipment: string[];
  is_active: boolean;
  assigned_lectures_count: number;
  created_at: string;
  updated_at: string;
}

export interface Subject {
  id: number;
  college_id: number;
  name: string;
  code: string;
  required_expertise?: string | null;
  subject_type: 'theory' | 'practical';
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface TimetableEntry {
  id: number;
  day_of_week: string;
  schedule_date?: string | null;
  start_time: string;
  end_time: string;
  class_id: number;
  class_name: string;
  subject_id: number;
  subject_name: string;
  subject_code: string;
  subject_type: 'theory' | 'practical' | string;
  faculty_id: number;
  faculty_name: string;
  room_id: number;
  room_number: string;
  room_type: 'classroom' | 'lab' | string;
  status: 'original' | 'modified' | 'unresolved' | string;
  change_note?: string | null;
  original_snapshot?: Record<string, any> | null;
  last_disruption_id?: number | null;
  updated_at?: string;
  preview_status?: string;
  preview_explanation?: string | null;
}

export interface ValidationCheckReport {
  is_valid: boolean;
  checks?: {
    faculty_clash: boolean;
    class_clash: boolean;
    room_clash: boolean;
    lab_constraint: boolean;
  };
  errors: Array<{ clash_type: string; severity: string; message: string; entry_ids?: number[] }>;
  warnings: Array<{ clash_type: string; severity: string; message: string; entry_ids?: number[] }>;
  total_entries?: number;
  clash_count?: number;
  warning_count?: number;
}

export interface Suggestion {
  id?: number;
  timetable_entry_id: number;
  action_type: 'replace_faculty' | 'replace_room' | 'reschedule_slot' | 'unresolved' | 'repair_previous' | string;
  is_valid: boolean;
  previous_state: Record<string, any>;
  proposed_state: Record<string, any>;
  explanation: string;
  validation_report: ValidationCheckReport;
  status?: string;
  proposed_faculty_id?: number | null;
  proposed_room_id?: number | null;
  proposed_start_time?: string | null;
  proposed_end_time?: string | null;
}

export interface Disruption {
  id: number;
  raw_message: string;
  parsed_data: Record<string, any>;
  parser_source: string;
  resource_type?: string | null;
  resource_name?: string | null;
  unavailable_from?: string | null;
  unavailable_until?: string | null;
  target_date?: string | null;
  day_of_week?: string | null;
  reason?: string | null;
  status: 'needs_clarification' | 'pending' | 'resolved' | 'partial' | 'unresolved' | 'rejected' | string;
  clarification_question?: string | null;
  summary?: string | null;
  created_at: string;
  resolved_at?: string | null;
  suggestions: Suggestion[];
}

export interface ReschedulingPlan {
  affected_count: number;
  resolved_count: number;
  unresolved_count: number;
  repaired_previous_count: number;
  status: string;
  summary: string;
  suggestions: Suggestion[];
  schedule_validation: ValidationCheckReport;
  preview_timetable: TimetableEntry[];
}

export interface NotificationItem {
  id: number;
  disruption_id?: number | null;
  timetable_entry_id?: number | null;
  class_name: string;
  subject_name: string;
  original_faculty?: string | null;
  new_faculty?: string | null;
  original_room?: string | null;
  new_room?: string | null;
  original_time?: string | null;
  new_time?: string | null;
  schedule_date?: string | null;
  reason?: string | null;
  notice_text: string;
  delivery_status: 'draft' | 'sent' | 'failed' | string;
  delivery_channel: string;
  delivery_note?: string | null;
  sent_at?: string | null;
  created_at: string;
}

export interface AuditLogItem {
  id: number;
  user_id?: number | null;
  user_email?: string | null;
  action: string;
  entity_type?: string | null;
  entity_id?: string | null;
  previous_values?: Record<string, any> | null;
  updated_values?: Record<string, any> | null;
  details?: string | null;
  ip_address?: string | null;
  created_at: string;
}

export interface DashboardSummary {
  today_day: string;
  ai_provider: string;
  smtp_configured: boolean;
  metrics: {
    total_faculty: number;
    total_classes: number;
    total_rooms: number;
    total_labs: number;
    total_rooms_and_labs: number;
    total_subjects: number;
    todays_lectures: number;
    modified_today: number;
    active_disruptions: number;
    resolved_disruptions: number;
    pending_changes: number;
    clash_count: number;
    schedule_is_valid: boolean;
  };
  today_timetable: Array<{
    id: number;
    start_time: string;
    end_time: string;
    class_name: string;
    subject_name: string;
    subject_type: string;
    faculty_name: string;
    room_number: string;
    room_type: string;
    status: string;
    change_note?: string | null;
  }>;
  recent_disruptions: Array<{
    id: number;
    raw_message: string;
    resource_type?: string | null;
    resource_name?: string | null;
    status: string;
    summary?: string | null;
    created_at: string;
  }>;
  recent_notifications: Array<{
    id: number;
    class_name: string;
    subject_name: string;
    notice_text: string;
    delivery_status: string;
    created_at: string;
  }>;
  recent_activity: Array<{
    id: number;
    action: string;
    user_email?: string | null;
    details?: string | null;
    created_at: string;
  }>;
}

