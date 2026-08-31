export interface TenantAdminUserSummary {
  id: string;
  email: string;
  is_active: boolean;
  is_tenant_admin: boolean;
  roles: { id: string; name: string }[];
  domains?: string[];
  last_login_at?: string | null;
}

export interface TenantAdminUserListResponse {
  data: TenantAdminUserSummary[];
  total: number;
  page: number;
  page_size: number;
}

export interface TenantAdminRoleSummary {
  id: string;
  name: string;
  scope_summary: string;
  users_assigned: number;
  departments: string[];
}

export interface TenantAdminRoleListResponse {
  data: TenantAdminRoleSummary[];
}

export interface DashboardAccessItem {
  id: string;
  name: string;
  locked: boolean;
  enabled: boolean;
}

export interface RoleDashboardAccessResponse {
  role_id: string;
  role_name: string;
  dashboards: DashboardAccessItem[];
  summary: { enabled: number; disabled: number; locked: number };
}

export interface ProcessNodeSchema {
  id: string;
  name: string;
  level: 'L3' | 'L4' | 'L5';
  enabled: boolean;
  children?: ProcessNodeSchema[] | null;
}

export interface RoleProcessMapAccessResponse {
  role_id: string;
  role_name: string;
  tree: ProcessNodeSchema[];
  summary: { enabled: number; disabled: number };
}

export interface AuditLogEntry {
  id: string;
  timestamp: string;
  actor: string;
  action: string;
  target: string | null;
  before: any;
  after: any;
  ip_address: string | null;
  event_type: string | null;
}

export interface AuditLogListResponse {
  data: AuditLogEntry[];
  total: number;
  page: number;
  page_size: number;
}

export interface TenantSettingsResponse {
  tenant_id: string;
  tenant_name: string;
  primary_domain: string | null;
  support_email: string | null;
  branding_logo_url: string | null;
  branding_primary_color: string | null;
  data_retention_days: number | null;
}

export type TenantAdminTab =
  | 'users'
  | 'roles'
  | 'dashboards'
  | 'process-maps'
  | 'audit-logs'
  | 'settings';
