export interface UserScope {
  id: string;
  email: string;
  is_c5i_admin: boolean;
  is_tenant_admin: boolean;
  tenant_id: string | null;
  scope?: {
    tenant_id: string | null;
    brands: string[];
    countries: string[];
    departments: string[];
    processes: string[];
    dashboards: string[];
    domains?: string[];
    default_domain?: string | null;
  };
}

export interface WizardStatus {
  tenant_id: string;
  current_step: string;
  is_complete: boolean;
}
