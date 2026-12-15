import { computed, inject, ref, type InjectionKey } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useI18n } from 'vue-i18n'
import dayjs from 'dayjs'
import { notificationsApi } from '@/api/notifications'
import {
  emptyConfluenceSettings,
  rbacApi,
  type BannerItem,
  type ConfluenceSettings,
  type ConfluenceTargetsPayload,
  type EmailDeliverySettings,
  type FestivalConfig,
  type LlmEffectiveConfig,
  type LlmFeatureConfig,
  type LlmFeatureKey,
  type LlmFeatureUpdate,
  type NotificationPreferenceFlags,
} from '@/api/rbac'

export type SystemSettingsSection =
  | 'general'
  | 'llm'
  | 'notification'
  | 'appearance'
  | 'integration'

export const SYSTEM_SETTINGS_SECTIONS: SystemSettingsSection[] = [
  'general',
  'llm',
  'notification',
  'appearance',
  'integration',
]

function clonePreferences(
  preferences: Record<string, NotificationPreferenceFlags>
): Record<string, NotificationPreferenceFlags> {
  return JSON.parse(JSON.stringify(preferences)) as Record<string, NotificationPreferenceFlags>
}

function emptyLlmEffective(): LlmEffectiveConfig {
  return { enabled: false, model: '', base_url: '', has_api_key: false }
}

function emptyLlmFeature(): LlmFeatureConfig {
  return {
    enabled: null,
    use_base: true,
    model: '',
    base_url: '',
    has_api_key: false,
    api_key_override: false,
    effective: emptyLlmEffective(),
  }
}

function emptyLlmFeatures(): Record<LlmFeatureKey, LlmFeatureConfig> {
  return {
    page_agent: emptyLlmFeature(),
    release_note_summary: emptyLlmFeature(),
  }
}

export function createSystemSettings() {
  const { t } = useI18n()

  const settings = ref({
    registration_enabled: true,
  })
  const saving = ref(false)

  const llmSettings = ref({
    enabled: false,
    model: '',
    base_url: '',
    api_key: '',
    has_api_key: false,
  })
  const llmEnv = ref<LlmEffectiveConfig>(emptyLlmEffective())
  const llmFeatures = ref<Record<LlmFeatureKey, LlmFeatureConfig>>(emptyLlmFeatures())
  const llmFeatureApiKeyInputs = ref<Record<LlmFeatureKey, string>>({
    page_agent: '',
    release_note_summary: '',
  })
  const llmSaving = ref(false)

  const banners = ref<BannerItem[]>([])
  const bannerSaving = ref(false)

  const festivals = ref<FestivalConfig[]>([])
  const festivalSaving = ref(false)

  const confluence = ref<ConfluenceSettings>(emptyConfluenceSettings())
  const confluenceSaving = ref(false)

  const notificationPreferences = ref<Record<string, NotificationPreferenceFlags>>({})
  const notificationPreferencesSaved = ref<Record<string, NotificationPreferenceFlags>>({})
  const notificationPreferencesLoading = ref(false)
  const notificationPreferencesSaving = ref(false)
  const testEmailSending = ref(false)

  const emailDeliveryDraft = ref('')
  const emailDeliverySaved = ref('')
  const emailDeliveryIsCustom = ref(false)
  const emailDeliveryPlaceholders = ref<string[]>([])
  const emailDeliveryHeaderPlaceholders = ref<string[]>([])
  const emailDeliveryLoading = ref(false)
  const emailDeliverySaving = ref(false)
  const emailDeliveryResetting = ref(false)

  function festivalWithinWindow(item: FestivalConfig): boolean {
    const today = dayjs().format('YYYY-MM-DD')
    if (item.start_date && today < item.start_date) return false
    if (item.end_date && today > item.end_date) return false
    return true
  }

  const festivalActiveToday = computed(() =>
    festivals.value.some((item) => item.enabled && festivalWithinWindow(item))
  )

  function bannerWithinWindow(banner: BannerItem): boolean {
    const now = dayjs()
    if (banner.start_date && now.isBefore(dayjs(banner.start_date))) return false
    if (banner.end_date && now.isAfter(dayjs(banner.end_date))) return false
    return true
  }

  const activeBannerCount = computed(
    () => banners.value.filter((banner) => banner.enabled && bannerWithinWindow(banner)).length
  )

  const describeJsonError = (error: unknown, source: string): string => {
    const message = error instanceof Error ? error.message : String(error)
    const located = message.match(/line (\d+) column (\d+)/)
    if (located) {
      return t('admin.systemSettings.emailDeliveryErrorAt', {
        line: Number(located[1]),
        column: Number(located[2]),
      })
    }
    const position = message.match(/position (\d+)/)
    if (position) {
      const offset = Math.min(Number(position[1]), source.length)
      const before = source.slice(0, offset)
      return t('admin.systemSettings.emailDeliveryErrorAt', {
        line: before.split('\n').length,
        column: offset - before.lastIndexOf('\n'),
      })
    }
    return t('admin.systemSettings.emailDeliveryError', { message })
  }

  const emailDeliveryHasText = computed(() => emailDeliveryDraft.value.trim().length > 0)
  const emailDeliveryPlaceholderLabel = (name: string) => `{{${name}}}`
  const emailDeliveryDirty = computed(() => emailDeliveryDraft.value !== emailDeliverySaved.value)
  const emailDeliveryLineCount = computed(() =>
    emailDeliveryHasText.value ? emailDeliveryDraft.value.split('\n').length : 0
  )
  const emailDeliveryJsonError = computed(() => {
    if (!emailDeliveryHasText.value) return ''
    try {
      JSON.parse(emailDeliveryDraft.value)
      return ''
    } catch (error) {
      return describeJsonError(error, emailDeliveryDraft.value)
    }
  })

  const notificationPreferencesDirty = computed(
    () =>
      JSON.stringify(notificationPreferences.value) !==
      JSON.stringify(notificationPreferencesSaved.value)
  )

  const sectionDirty = computed<Record<SystemSettingsSection, boolean>>(() => ({
    general: false,
    llm: false,
    notification: notificationPreferencesDirty.value || emailDeliveryDirty.value,
    appearance: false,
    integration: false,
  }))

  function discardSectionChanges(section: SystemSettingsSection) {
    if (section !== 'notification') return
    notificationPreferences.value = clonePreferences(notificationPreferencesSaved.value)
    emailDeliveryDraft.value = emailDeliverySaved.value
  }

  const loadSettings = async () => {
    try {
      const response = await rbacApi.getRegistrationEnabled()
      settings.value.registration_enabled = response.registration_enabled
    } catch (error) {
      console.error('Failed to load settings:', error)
      ElMessage.error(t('admin.systemSettings.loadFailed'))
    }
  }

  const loadLlmSettings = async () => {
    try {
      const response = await rbacApi.getLlmConfig()
      const base = response.base
      llmSettings.value.enabled = base?.enabled ?? response.enabled
      llmSettings.value.model = base?.stored?.model ?? response.model ?? ''
      llmSettings.value.base_url = base?.stored?.base_url ?? response.base_url ?? ''
      llmSettings.value.has_api_key = base?.has_api_key ?? response.has_api_key ?? false
      llmSettings.value.api_key = ''
      llmEnv.value = response.env ?? emptyLlmEffective()
      const features = response.features
      llmFeatures.value = {
        page_agent: { ...emptyLlmFeature(), ...(features?.page_agent ?? {}) },
        release_note_summary: {
          ...emptyLlmFeature(),
          ...(features?.release_note_summary ?? {}),
        },
      }
      llmFeatureApiKeyInputs.value = { page_agent: '', release_note_summary: '' }
    } catch (error) {
      console.error('Failed to load LLM settings:', error)
      ElMessage.error(t('admin.systemSettings.loadFailed'))
    }
  }

  const handleRegistrationToggle = async (value: boolean) => {
    saving.value = true
    try {
      await rbacApi.updateRegistrationEnabled(value)
      ElMessage.success(t('admin.systemSettings.saveSuccess'))
    } catch (error: any) {
      console.error('Failed to save settings:', error)
      ElMessage.error(error.response?.data?.detail || t('admin.systemSettings.saveFailed'))
      settings.value.registration_enabled = !value
    } finally {
      saving.value = false
    }
  }

  interface LlmBasePatch {
    enabled?: boolean
    model?: string
    base_url?: string
    api_key?: string
  }

  function notifyLlmConfigChanged() {
    window.dispatchEvent(new CustomEvent('pageagent-config-changed'))
    window.dispatchEvent(new CustomEvent('llm-config-changed'))
  }

  const handleLlmBaseSave = async (patch: LlmBasePatch) => {
    llmSaving.value = true
    try {
      await rbacApi.updateLlmConfig(patch)
      await loadLlmSettings()
      notifyLlmConfigChanged()
      ElMessage.success(t('admin.systemSettings.saveSuccess'))
    } catch (error: any) {
      console.error('Failed to save LLM settings:', error)
      ElMessage.error(error.response?.data?.detail || t('admin.systemSettings.saveFailed'))
      await loadLlmSettings()
    } finally {
      llmSaving.value = false
    }
  }

  const handleLlmFeatureSave = async (feature: LlmFeatureKey, patch: LlmFeatureUpdate) => {
    llmSaving.value = true
    try {
      await rbacApi.updateLlmConfig({ features: { [feature]: patch } })
      await loadLlmSettings()
      notifyLlmConfigChanged()
      ElMessage.success(t('admin.systemSettings.saveSuccess'))
    } catch (error: any) {
      console.error('Failed to save LLM feature settings:', error)
      ElMessage.error(error.response?.data?.detail || t('admin.systemSettings.saveFailed'))
      await loadLlmSettings()
    } finally {
      llmSaving.value = false
    }
  }

  const handleLlmFeatureApiKeyBlur = async (feature: LlmFeatureKey) => {
    const apiKey = llmFeatureApiKeyInputs.value[feature]
    if (!apiKey) return
    await handleLlmFeatureSave(feature, { api_key: apiKey, api_key_override: true })
  }

  const clearLlmFeatureApiKey = async (feature: LlmFeatureKey) => {
    await handleLlmFeatureSave(feature, { api_key: '', api_key_override: true })
  }

  function normalizeBanner(banner: BannerItem): BannerItem {
    return {
      ...banner,
      content: banner.content.trim(),
      start_date: banner.start_date || '',
      end_date: banner.end_date || '',
      link_url: (banner.link_url || '').trim(),
      link_label: (banner.link_label || '').trim(),
    }
  }

  async function persistBanners(next: BannerItem[]): Promise<boolean> {
    bannerSaving.value = true
    try {
      const response = await rbacApi.updateBanner({ banners: next.map(normalizeBanner) })
      banners.value = (response.banners ?? next).map(normalizeBanner)
      return true
    } catch (error: any) {
      console.error('Failed to save banner settings:', error)
      ElMessage.error(error.response?.data?.detail || t('admin.systemSettings.saveFailed'))
      return false
    } finally {
      bannerSaving.value = false
    }
  }

  const loadBannerSettings = async () => {
    try {
      const config = await rbacApi.getBanner()
      banners.value = (config.banners ?? []).map(normalizeBanner)
    } catch (error) {
      console.error('Failed to load banner settings:', error)
      ElMessage.error(t('admin.systemSettings.loadFailed'))
    }
  }

  async function persistFestivals(next: FestivalConfig[]): Promise<boolean> {
    festivalSaving.value = true
    try {
      const response = await rbacApi.updateFestivalAnimation({
        festivals: next.map((item) => ({
          ...item,
          custom_colors: (item.custom_colors ?? []).filter(
            (color): color is string => typeof color === 'string' && color.length > 0
          ),
        })),
      })
      festivals.value = response.festivals
      return true
    } catch (error: any) {
      console.error('Failed to save festival settings:', error)
      ElMessage.error(error.response?.data?.detail || t('admin.systemSettings.saveFailed'))
      return false
    } finally {
      festivalSaving.value = false
    }
  }

  const loadFestivalSettings = async () => {
    try {
      const config = await rbacApi.getFestivalAnimation()
      festivals.value = config.festivals ?? []
    } catch (error) {
      console.error('Failed to load festival settings:', error)
      ElMessage.error(t('admin.systemSettings.loadFailed'))
    }
  }

  const loadConfluenceSettings = async () => {
    try {
      confluence.value = await rbacApi.getConfluenceTargets()
    } catch (error) {
      console.error('Failed to load Confluence settings:', error)
      ElMessage.error(t('admin.systemSettings.loadFailed'))
    }
  }

  async function persistConfluence(payload: ConfluenceTargetsPayload): Promise<boolean> {
    confluenceSaving.value = true
    try {
      const response = await rbacApi.updateConfluenceTargets(payload)
      confluence.value = {
        instance: response.instance,
        projects: response.projects,
        repositories: response.repositories,
        resolved: response.resolved,
      }
      return true
    } catch (error: any) {
      console.error('Failed to save Confluence targets:', error)
      ElMessage.error(error.response?.data?.detail || t('admin.systemSettings.saveFailed'))
      return false
    } finally {
      confluenceSaving.value = false
    }
  }

  const loadNotificationPreferences = async () => {
    notificationPreferencesLoading.value = true
    try {
      const config = await rbacApi.getNotificationPreferences()
      notificationPreferences.value = clonePreferences(config.preferences)
      notificationPreferencesSaved.value = clonePreferences(config.preferences)
    } catch (error) {
      console.error('Failed to load notification preferences:', error)
      ElMessage.error(t('admin.systemSettings.loadFailed'))
    } finally {
      notificationPreferencesLoading.value = false
    }
  }

  const saveNotificationPreferences = async () => {
    notificationPreferencesSaving.value = true
    try {
      const response = await rbacApi.updateNotificationPreferences(notificationPreferences.value)
      notificationPreferences.value = clonePreferences(response.preferences)
      notificationPreferencesSaved.value = clonePreferences(response.preferences)
      ElMessage.success(t('admin.systemSettings.saveSuccess'))
    } catch (error: any) {
      console.error('Failed to save notification preferences:', error)
      ElMessage.error(error.response?.data?.detail || t('admin.systemSettings.saveFailed'))
    } finally {
      notificationPreferencesSaving.value = false
    }
  }

  const sendTestEmail = async () => {
    testEmailSending.value = true
    try {
      const result = await notificationsApi.sendTestNotification({
        type: 'test_email',
        title: t('notifications.test_email_title'),
        message: t('notifications.test_email_message'),
        priority: 'normal',
        channel: 'email',
      })
      if (result.email_status === 'sent') {
        ElMessage.success(t('notifications.test_email_sent'))
      } else {
        ElMessage.warning(
          t('notifications.test_email_not_sent', {
            reason: result.email_detail || result.email_status,
          })
        )
      }
    } catch (error: any) {
      console.error('Failed to send test email:', error)
      ElMessage.error(error.response?.data?.detail || t('notifications.test_email_error'))
    } finally {
      testEmailSending.value = false
    }
  }

  const applyEmailDelivery = (config: EmailDeliverySettings) => {
    const formatted = JSON.stringify(config.delivery, null, 2)
    emailDeliveryDraft.value = formatted
    emailDeliverySaved.value = formatted
    emailDeliveryIsCustom.value = config.is_custom
    emailDeliveryPlaceholders.value = config.placeholders
    emailDeliveryHeaderPlaceholders.value = config.header_placeholders
  }

  const loadEmailDelivery = async () => {
    emailDeliveryLoading.value = true
    try {
      applyEmailDelivery(await rbacApi.getEmailDelivery())
    } catch (error: any) {
      console.error('Failed to load email delivery:', error)
      ElMessage.error(
        error.response?.data?.detail || t('admin.systemSettings.emailDeliveryLoadFailed')
      )
    } finally {
      emailDeliveryLoading.value = false
    }
  }

  const saveEmailDelivery = async () => {
    let parsed: Record<string, unknown>
    try {
      parsed = JSON.parse(emailDeliveryDraft.value)
    } catch {
      ElMessage.error(t('admin.systemSettings.emailDeliveryInvalidJson'))
      return
    }

    emailDeliverySaving.value = true
    try {
      applyEmailDelivery(await rbacApi.updateEmailDelivery(parsed))
      ElMessage.success(t('admin.systemSettings.saveSuccess'))
    } catch (error: any) {
      console.error('Failed to save email delivery:', error)
      ElMessage.error(
        error.response?.data?.detail || t('admin.systemSettings.emailDeliverySaveFailed')
      )
    } finally {
      emailDeliverySaving.value = false
    }
  }

  const formatEmailDelivery = () => {
    try {
      emailDeliveryDraft.value = JSON.stringify(JSON.parse(emailDeliveryDraft.value), null, 2)
    } catch {
      ElMessage.error(t('admin.systemSettings.emailDeliveryInvalidJson'))
    }
  }

  const resetEmailDelivery = async () => {
    try {
      await ElMessageBox.confirm(
        t('admin.systemSettings.emailDeliveryResetConfirm'),
        t('admin.systemSettings.emailDeliveryReset'),
        {
          type: 'warning',
          confirmButtonText: t('common.confirm'),
          cancelButtonText: t('common.cancel'),
        }
      )
    } catch {
      return
    }

    emailDeliveryResetting.value = true
    try {
      applyEmailDelivery(await rbacApi.resetEmailDelivery())
      ElMessage.success(t('admin.systemSettings.emailDeliveryResetDone'))
    } catch (error: any) {
      console.error('Failed to reset email delivery:', error)
      ElMessage.error(
        error.response?.data?.detail || t('admin.systemSettings.emailDeliverySaveFailed')
      )
    } finally {
      emailDeliveryResetting.value = false
    }
  }

  async function loadAll() {
    await Promise.all([
      loadSettings(),
      loadLlmSettings(),
      loadBannerSettings(),
      loadFestivalSettings(),
      loadConfluenceSettings(),
      loadNotificationPreferences(),
      loadEmailDelivery(),
    ])
  }

  return {
    settings,
    saving,
    llmSettings,
    llmEnv,
    llmFeatures,
    llmFeatureApiKeyInputs,
    llmSaving,
    banners,
    bannerSaving,
    festivals,
    festivalSaving,
    festivalActiveToday,
    activeBannerCount,
    confluence,
    confluenceSaving,
    notificationPreferences,
    notificationPreferencesLoading,
    notificationPreferencesSaving,
    testEmailSending,
    emailDeliveryDraft,
    emailDeliverySaved,
    emailDeliveryIsCustom,
    emailDeliveryPlaceholders,
    emailDeliveryHeaderPlaceholders,
    emailDeliveryLoading,
    emailDeliverySaving,
    emailDeliveryResetting,
    emailDeliveryHasText,
    emailDeliveryDirty,
    emailDeliveryLineCount,
    emailDeliveryJsonError,
    emailDeliveryPlaceholderLabel,
    sectionDirty,
    loadSettings,
    loadLlmSettings,
    handleRegistrationToggle,
    handleLlmBaseSave,
    handleLlmFeatureSave,
    handleLlmFeatureApiKeyBlur,
    clearLlmFeatureApiKey,
    normalizeBanner,
    persistBanners,
    loadBannerSettings,
    persistFestivals,
    loadFestivalSettings,
    loadConfluenceSettings,
    persistConfluence,
    loadNotificationPreferences,
    saveNotificationPreferences,
    sendTestEmail,
    loadEmailDelivery,
    saveEmailDelivery,
    formatEmailDelivery,
    resetEmailDelivery,
    discardSectionChanges,
    loadAll,
  }
}

export type SystemSettingsContext = ReturnType<typeof createSystemSettings>

export const SYSTEM_SETTINGS_KEY: InjectionKey<SystemSettingsContext> = Symbol('system-settings')

export function useSystemSettingsContext(): SystemSettingsContext {
  const context = inject(SYSTEM_SETTINGS_KEY)
  if (!context) {
    throw new Error('System settings context is not provided')
  }
  return context
}
