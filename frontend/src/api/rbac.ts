import request from '@/utils/request'
import type { Role, RoleAssignment, RoleAssignmentRequest } from '@/types'

// Delegation types
export interface DelegationCreate {
  delegatee_id: number
  role_id: number
  resource_type: string
  resource_id?: string | null
  delegation_scope: Record<string, string[]>
  starts_at: string
  expires_at: string
  reason?: string | null
}

export interface DelegationResponse {
  id: number
  auth_user_id: number
  delegatee_username?: string | null
  delegatee_display_name?: string | null
  role_id: number
  role_name?: string | null
  resource_type: string
  resource_id?: string | null
  granted_by?: number | null
  delegator_id?: number | null
  delegator_username?: string | null
  delegator_display_name?: string | null
  is_delegated: boolean
  delegation_status?: string | null
  delegation_scope?: Record<string, string[]> | null
  delegation_reason?: string | null
  starts_at?: string | null
  expires_at?: string | null
  revoked_by?: number | null
  revoked_at?: string | null
  created_at: string
}

export interface DelegationRevoke {
  reason?: string | null
}

export interface DelegationListQuery {
  delegator_id?: number | null
  delegator_username?: string | null
  delegatee_id?: number | null
  delegatee_username?: string | null
  status?: string | null
  include_expired?: boolean
}

// Admin-managed notification preferences (system-wide)
export interface NotificationPreferenceType {
  notification_type: string
  default_email_enabled: boolean
}

export interface NotificationPreferenceFlags {
  email_enabled: boolean
}

export interface NotificationPreferencesSettings {
  types: NotificationPreferenceType[]
  preferences: Record<string, NotificationPreferenceFlags>
}

export interface EmailDeliverySettings {
  delivery: Record<string, unknown>
  default_delivery: Record<string, unknown>
  placeholders: string[]
  header_placeholders: string[]
  is_custom: boolean
}

export type LlmFeatureKey = 'page_agent' | 'release_note_summary'

export interface LlmEffectiveConfig {
  enabled: boolean
  model: string
  base_url: string
  has_api_key: boolean
}

export interface LlmBaseStoredConfig {
  enabled: boolean | null
  model: string
  base_url: string
  has_api_key: boolean
}

export interface LlmBaseConfig extends LlmEffectiveConfig {
  stored: LlmBaseStoredConfig
}

export interface LlmFeatureConfig {
  enabled: boolean | null
  use_base: boolean
  model: string
  base_url: string
  has_api_key: boolean
  api_key_override: boolean
  effective: LlmEffectiveConfig
}

export interface LlmSettingsResponse {
  enabled: boolean
  model: string
  base_url: string
  has_api_key: boolean
  base: LlmBaseConfig
  env: LlmEffectiveConfig
  features: Record<LlmFeatureKey, LlmFeatureConfig>
}

export interface LlmFeatureUpdate {
  enabled?: boolean | null
  use_base?: boolean
  model?: string
  base_url?: string
  api_key?: string
  api_key_override?: boolean
}

export interface LlmSettingsUpdate {
  enabled?: boolean
  model?: string
  base_url?: string
  api_key?: string
  features?: Partial<Record<LlmFeatureKey, LlmFeatureUpdate>>
}

// RBAC API
export const rbacApi = {
  // Get all roles
  getRoles(): Promise<Role[]> {
    return request.get('/rbac/roles')
  },

  // Get role by ID
  getRoleById(roleId: number): Promise<Role> {
    return request.get(`/rbac/roles/${roleId}`)
  },

  // Create role
  createRole(data: Omit<Role, 'id' | 'created_at'>): Promise<Role> {
    return request.post('/rbac/roles', data)
  },

  // Update role
  updateRole(roleId: number, data: Partial<Role>): Promise<Role> {
    return request.put(`/rbac/roles/${roleId}`, data)
  },

  // Get user roles
  getUserRoles(userId: number): Promise<RoleAssignment[]> {
    return request.get(`/rbac/users/${userId}/roles`)
  },

  // Assign role to user
  assignRole(userId: number, data: RoleAssignmentRequest): Promise<RoleAssignment> {
    return request.post(`/rbac/users/${userId}/roles`, data)
  },

  // Revoke role from user
  revokeRole(
    userId: number,
    roleId: number,
    resourceType: string,
    resourceId?: string | null
  ): Promise<void> {
    return request.delete(`/rbac/users/${userId}/roles/${roleId}`, {
      params: { resource_type: resourceType, resource_id: resourceId },
    })
  },

  // ===== Delegation APIs =====

  // Create delegation
  createDelegation(data: DelegationCreate): Promise<DelegationResponse> {
    return request.post('/rbac/delegations', data)
  },

  // List delegations
  listDelegations(params?: DelegationListQuery): Promise<DelegationResponse[]> {
    return request.get('/rbac/delegations', { params })
  },

  // Revoke delegation
  revokeDelegation(assignmentId: number, data?: DelegationRevoke): Promise<void> {
    return request.delete(`/rbac/delegations/${assignmentId}`, { data })
  },

  // Get user's delegations (sent or received)
  getUserDelegations(
    userId: number,
    direction: 'sent' | 'received' = 'received',
    includeExpired: boolean = false
  ): Promise<DelegationResponse[]> {
    return request.get(`/rbac/delegations/users/${userId}`, {
      params: { direction, include_expired: includeExpired },
    })
  },

  // Cleanup expired delegations (admin only)
  cleanupExpiredDelegations(): Promise<{ message: string; updated_count: number }> {
    return request.post('/rbac/delegations/cleanup-expired')
  },

  // ===== System Settings APIs =====

  // Get registration enabled setting
  getRegistrationEnabled(): Promise<{ registration_enabled: boolean }> {
    return request.get('/rbac/settings/registration-enabled')
  },

  // Update registration enabled setting
  updateRegistrationEnabled(enabled: boolean): Promise<{ message: string; registration_enabled: boolean }> {
    return request.put('/rbac/settings/registration-enabled', { registration_enabled: enabled })
  },

  /** Get the system-wide notification preferences (admin only) */
  getNotificationPreferences(): Promise<NotificationPreferencesSettings> {
    return request.get('/rbac/settings/notification-preferences')
  },

  /** Replace the system-wide notification preferences (admin only) */
  updateNotificationPreferences(
    preferences: Record<string, NotificationPreferenceFlags>
  ): Promise<NotificationPreferencesSettings & { message: string }> {
    return request.put('/rbac/settings/notification-preferences', { preferences })
  },

  /** Get the HTTP email gateway configuration (admin only) */
  getEmailDelivery(): Promise<EmailDeliverySettings> {
    return request.get('/rbac/settings/email-delivery')
  },

  /** Replace the HTTP email gateway configuration (admin only) */
  updateEmailDelivery(delivery: Record<string, unknown>): Promise<EmailDeliverySettings> {
    return request.put('/rbac/settings/email-delivery', { delivery })
  },

  /** Drop the saved configuration so the environment supplies the call again */
  resetEmailDelivery(): Promise<EmailDeliverySettings> {
    return request.delete('/rbac/settings/email-delivery')
  },

  // ===== LLM Settings APIs =====

  /** Get base and per-feature LLM settings (api keys excluded from response) */
  getLlmConfig(): Promise<LlmSettingsResponse> {
    return request.get('/rbac/settings/llm')
  },

  /** Update base LLM settings and/or per-feature overrides */
  updateLlmConfig(data: LlmSettingsUpdate): Promise<{ message: string }> {
    return request.put('/rbac/settings/llm', data)
  },

  // ===== JIRA Settings APIs =====

  /** Get the JIRA base URL / project keys used to link ticket keys */
  getJiraSettings(): Promise<{ base_url: string; project_keys: string[] }> {
    return request.get('/rbac/settings/jira')
  },

  // ===== Banner Settings APIs =====

  /** Get the announcement banners of the reviews page */
  getBanner(): Promise<BannersConfig> {
    return request.get('/rbac/settings/banner')
  },

  /** Replace the announcement banners of the reviews page */
  updateBanner(data: BannersConfig): Promise<{ message: string; banners: BannerItem[] }> {
    return request.put('/rbac/settings/banner', data)
  },

  // ===== Festival Animation APIs =====

  /** Get the festival animation configs (public, no auth required) */
  getFestivalAnimation(): Promise<FestivalSettings> {
    return request.get('/rbac/settings/festival')
  },

  /** Replace the festival animation config list (admin only) */
  updateFestivalAnimation(data: FestivalSettings): Promise<{
    message: string
    festivals: FestivalConfig[]
  }> {
    return request.put('/rbac/settings/festival', data)
  },

  // ===== Confluence Publishing Target APIs =====

  /** Get where each project and repository publishes, and what each resolves to */
  getConfluenceTargets(): Promise<ConfluenceSettings> {
    return request.get('/rbac/settings/confluence')
  },

  /** Replace the publishing targets of every project and repository */
  updateConfluenceTargets(
    data: ConfluenceTargetsPayload
  ): Promise<ConfluenceSettings & { message: string }> {
    return request.put('/rbac/settings/confluence', data)
  },
}

export type BannerLevel = 'info' | 'warning' | 'success'

/**
 * One announcement banner.
 *
 * `id` identifies the banner across saves so that a dismissal sticks; a banner
 * saved without one is given a derived id by the server. `start_date`/`end_date`
 * are ISO 8601 and empty means "no bound". `priority` orders the banners that are
 * within their window at the same time, highest first.
 */
export interface BannerItem {
  id: string
  enabled: boolean
  content: string
  start_date: string
  end_date: string
  level: BannerLevel
  link_url: string
  link_label: string
  priority: number
}

export interface BannersConfig {
  banners: BannerItem[]
}

export type FestivalEffect =
  | 'christmas'
  | 'spring_festival'
  | 'mid_autumn'
  | 'new_year'
  | 'custom'

/**
 * The festival animation config. `start_date`/`end_date` are `YYYY-MM-DD` and
 * both are required when enabled; the animation plays while today is inside
 * the window. `duration_seconds` caps how long one play lasts (5-120), and
 * `speed` scales how fast the particles move (0.2x - 3x, 1 = default). The
 * `custom_*` fields only matter for the `custom` effect: a greeting name, the
 * emoji used as particles, and up to six confetti colors.
 */
export interface FestivalConfig {
  /** Server-assigned when missing; identifies the entry in the admin list. */
  id: string
  enabled: boolean
  effect: FestivalEffect
  start_date: string
  end_date: string
  duration_seconds: number
  speed: number
  custom_name: string
  custom_emoji: string
  custom_colors: string[]
}

/** The whole festival animation config: several entries can play in parallel. */
export interface FestivalSettings {
  festivals: FestivalConfig[]
}

/** A festival entry with the fields an empty one starts from. */
export function createFestivalItem(patch: Partial<FestivalConfig> = {}): FestivalConfig {
  return {
    id: `festival-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 8)}`,
    enabled: true,
    effect: 'christmas',
    start_date: '',
    end_date: '',
    duration_seconds: 15,
    speed: 1.0,
    custom_name: '',
    custom_emoji: '',
    custom_colors: [],
    ...patch,
  }
}

/** A banner with the fields an empty one starts from. */
export function createBanner(patch: Partial<BannerItem> = {}): BannerItem {
  return {
    id: `banner-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 8)}`,
    enabled: true,
    content: '',
    start_date: '',
    end_date: '',
    level: 'info',
    link_url: '',
    link_label: '',
    priority: 0,
    ...patch,
  }
}

/** Which level a resolved value came from, or where one is being set. */
export type ConfluenceSource = 'instance' | 'project' | 'repository'

/** Where a whole project publishes; its repositories inherit it. */
export interface ConfluenceProjectTarget {
  project_key: string
  /** Empty means "not decided here", which is what lets the level below decide. */
  space_key: string
  parent_page_id: string
  /**
   * Whether this level's repositories are written to Confluence at all, by hand or
   * automatically. `null` inherits, `true`/`false` is a decision taken here.
   */
  enabled: boolean | null
  /**
   * Whether publishing writes them by itself. Switching it off leaves the manual
   * sync, and the backend's own switch is a ceiling over the result.
   */
  auto_sync: boolean | null
}

/** Where one repository publishes. */
export interface ConfluenceRepositoryTarget extends ConfluenceProjectTarget {
  repository_slug: string
}

/** The target one repository resolves to today, and where each part came from. */
export interface ConfluenceResolvedTarget {
  project_key: string
  repository_slug: string
  app_name: string | null
  space_key: string
  parent_page_id: string
  enabled: boolean
  auto_sync: boolean
  space_source: ConfluenceSource
  parent_source: ConfluenceSource
  enabled_source: ConfluenceSource
  auto_sync_source: ConfluenceSource
  /** Whether either level says anything about this repository. */
  configured: boolean
}

/** The instance-wide fallback, which comes from the backend's environment. */
export interface ConfluenceInstanceDefaults {
  space_key: string
  parent_page_id: string
  /** Whether repositories publish at all unless a level says otherwise. */
  enabled: boolean
  /** Whether anything syncs by itself, and the ceiling over the levels below. */
  auto_sync: boolean
  base_url: string
  has_credentials: boolean
}

export interface ConfluenceSettings {
  instance: ConfluenceInstanceDefaults
  projects: ConfluenceProjectTarget[]
  repositories: ConfluenceRepositoryTarget[]
  resolved: ConfluenceResolvedTarget[]
}

export interface ConfluenceTargetsPayload {
  projects: ConfluenceProjectTarget[]
  repositories: ConfluenceRepositoryTarget[]
}

/** A project target with the fields a new one starts from. */
export function createProjectTarget(
  patch: Partial<ConfluenceProjectTarget> = {}
): ConfluenceProjectTarget {
  return {
    project_key: '',
    space_key: '',
    parent_page_id: '',
    enabled: null,
    auto_sync: null,
    ...patch,
  }
}

/** A repository target with the fields a new one starts from. */
export function createRepositoryTarget(
  patch: Partial<ConfluenceRepositoryTarget> = {}
): ConfluenceRepositoryTarget {
  return { ...createProjectTarget(), repository_slug: '', ...patch }
}

/** An empty payload, for the state before the settings have been read. */
export function emptyConfluenceSettings(): ConfluenceSettings {
  return {
    instance: {
      space_key: '',
      parent_page_id: '',
      enabled: false,
      auto_sync: false,
      base_url: '',
      has_credentials: false,
    },
    projects: [],
    repositories: [],
    resolved: [],
  }
}
