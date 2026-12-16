import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { DOMWrapper, flushPromises, mount } from '@vue/test-utils'
import ElementPlus, { ElMessage, ElMessageBox } from 'element-plus'
import { createI18n } from 'vue-i18n'
import { createMemoryHistory, createRouter } from 'vue-router'
import dayjs from 'dayjs'
import SystemSettingsView from '@/views/admin/SystemSettingsView.vue'
import {
  rbacApi,
  type BannerItem,
  type ConfluenceResolvedTarget,
  type ConfluenceSettings,
  type ConfluenceTargetsPayload,
  type EmailDeliverySettings,
  type LlmFeatureConfig,
  type LlmSettingsResponse,
  type NotificationPreferenceFlags,
} from '@/api/rbac'
import { notificationsApi } from '@/api/notifications'
import enMessages from '@/locales/en.json'

vi.mock('@/api/notifications', () => ({
  notificationsApi: {
    sendTestNotification: vi.fn().mockResolvedValue({ email_status: 'sent' }),
  },
}))

// `createBanner` is a real helper the view uses, so the module is only partly faked.
vi.mock('@/api/rbac', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@/api/rbac')>()
  return {
    ...actual,
    rbacApi: {
      getRegistrationEnabled: vi.fn(),
      updateRegistrationEnabled: vi.fn(),
      getLlmConfig: vi.fn(),
      updateLlmConfig: vi.fn(),
      getBanner: vi.fn(),
      updateBanner: vi.fn(),
      getFestivalAnimation: vi.fn(),
      updateFestivalAnimation: vi.fn(),
      getConfluenceTargets: vi.fn(),
      updateConfluenceTargets: vi.fn(),
      getNotificationPreferences: vi.fn(),
      updateNotificationPreferences: vi.fn(),
      getEmailDelivery: vi.fn(),
      updateEmailDelivery: vi.fn(),
      resetEmailDelivery: vi.fn(),
    },
  }
})

/* eslint-disable @typescript-eslint/no-explicit-any */
type AnyWrapper = any

const messages = enMessages.admin.systemSettings
const mountedWrappers: AnyWrapper[] = []
const START = '2026-10-01T00:00:00+08:00'

function banner(patch: Partial<BannerItem> = {}): BannerItem {
  return {
    id: 'b1',
    enabled: true,
    content: 'A notice',
    start_date: '',
    end_date: '',
    level: 'info',
    link_url: '',
    link_label: '',
    priority: 0,
    ...patch,
  }
}

function notificationFlags(patch: Partial<NotificationPreferenceFlags> = {}): NotificationPreferenceFlags {
  return {
    email_enabled: true,
    ...patch,
  }
}

function emailDeliverySettings(
  patch: Partial<EmailDeliverySettings> = {}
): EmailDeliverySettings {
  return {
    delivery: {
      url: 'https://mail.internal/generic/email',
      method: 'POST',
      payload: { subject: '{{subject}}' },
    },
    default_delivery: {},
    placeholders: ['to', 'subject'],
    header_placeholders: ['token'],
    is_custom: false,
    ...patch,
  }
}

function llmFeature(patch: Partial<LlmFeatureConfig> = {}): LlmFeatureConfig {
  return {
    enabled: null,
    use_base: true,
    model: '',
    base_url: '',
    has_api_key: false,
    api_key_override: false,
    effective: { enabled: false, model: '', base_url: '', has_api_key: false },
    ...patch,
  }
}

function llmSettingsResponse(patch: Partial<LlmSettingsResponse> = {}): LlmSettingsResponse {
  const base = {
    enabled: false,
    model: '',
    base_url: '',
    has_api_key: false,
    stored: { enabled: null, model: '', base_url: '', has_api_key: false },
    ...(patch.base ?? {}),
  }
  return {
    enabled: base.enabled,
    model: base.model,
    base_url: base.base_url,
    has_api_key: base.has_api_key,
    base,
    env: { enabled: false, model: '', base_url: '', has_api_key: false, ...(patch.env ?? {}) },
    features: {
      page_agent: llmFeature(patch.features?.page_agent),
      release_note_summary: llmFeature(patch.features?.release_note_summary),
    },
  }
}

async function mountView(
  banners: BannerItem[],
  confluence: ConfluenceSettings = noTargets(),
  section?: string,
  llmResponse: LlmSettingsResponse = llmSettingsResponse()
) {
  vi.mocked(rbacApi.getRegistrationEnabled).mockResolvedValue({ registration_enabled: true })
  vi.mocked(rbacApi.getLlmConfig).mockResolvedValue(llmResponse)
  vi.mocked(rbacApi.updateLlmConfig).mockResolvedValue({ message: 'ok' })
  vi.mocked(rbacApi.getBanner).mockResolvedValue({ banners })
  vi.mocked(rbacApi.getFestivalAnimation).mockResolvedValue({ festivals: [] })
  vi.mocked(rbacApi.getConfluenceTargets).mockResolvedValue(confluence)
  vi.mocked(rbacApi.getNotificationPreferences).mockResolvedValue({
    types: [],
    preferences: { pat_expiry: notificationFlags() },
  })
  vi.mocked(rbacApi.updateNotificationPreferences).mockImplementation(async (preferences) => ({
    message: 'ok',
    types: [],
    preferences,
  }))
  // Answer the way the endpoint does, so the list the view keeps is the list it sent.
  vi.mocked(rbacApi.updateBanner).mockImplementation(async (data) => ({
    message: 'ok',
    banners: data.banners,
  }))
  vi.mocked(rbacApi.updateConfluenceTargets).mockImplementation(async (data) => ({
    message: 'ok',
    ...confluence,
    projects: data.projects,
    repositories: data.repositories,
  }))

  const emailDelivery = emailDeliverySettings()
  vi.mocked(rbacApi.getEmailDelivery).mockResolvedValue(emailDelivery)
  vi.mocked(rbacApi.updateEmailDelivery).mockImplementation(async (delivery) => ({
    ...emailDelivery,
    delivery,
    is_custom: true,
  }))
  vi.mocked(rbacApi.resetEmailDelivery).mockResolvedValue(emailDelivery)

  const router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: '/admin/settings', name: 'SystemSettings', component: SystemSettingsView }],
  })
  await router.push(section ? `/admin/settings?section=${section}` : '/admin/settings')
  await router.isReady()

  const i18n = createI18n({ legacy: false, locale: 'en', messages: { en: enMessages } })
  const wrapper = mount(SystemSettingsView, {
    global: { plugins: [ElementPlus, i18n, router] },
  })
  mountedWrappers.push(wrapper)
  await flushPromises()
  // The dialogs are append-to-body, so their DOM teleports outside the
  // wrapper - anchor at document.body instead. Declaration order is preserved
  // by teleport, so first = banner dialog, last = confluence target dialog.
  const bodyDialogs = () => Array.from(document.body.querySelectorAll('.el-dialog'))
  return {
    wrapper,
    router,
    dialog: () => new DOMWrapper(bodyDialogs()[0]),
    targetDialog: () => {
      const dialogs = bodyDialogs()
      return new DOMWrapper(dialogs[dialogs.length - 1])
    },
  }
}

function lastSent(): BannerItem[] {
  const calls = vi.mocked(rbacApi.updateBanner).mock.calls
  return calls.length ? calls[calls.length - 1][0].banners : []
}

/** A repository as the server resolves it, with the level each value came from. */
function resolvedRow(patch: Partial<ConfluenceResolvedTarget> = {}): ConfluenceResolvedTarget {
  return {
    project_key: 'PROJ',
    repository_slug: 'my-repo',
    app_name: 'My App',
    space_key: 'DOC',
    parent_page_id: '',
    enabled: true,
    auto_sync: true,
    space_source: 'instance',
    parent_source: 'instance',
    enabled_source: 'instance',
    auto_sync_source: 'instance',
    configured: false,
    ...patch,
  }
}

/** An instance with credentials and a space of its own, and nothing configured yet. */
function noTargets(patch: Partial<ConfluenceSettings> = {}): ConfluenceSettings {
  return {
    instance: {
      space_key: 'DOC',
      parent_page_id: '',
      enabled: true,
      auto_sync: true,
      base_url: 'https://confluence.local',
      has_credentials: true,
    },
    projects: [],
    repositories: [],
    resolved: [],
    ...patch,
  }
}

function lastTargets(): ConfluenceTargetsPayload {
  const calls = vi.mocked(rbacApi.updateConfluenceTargets).mock.calls
  return calls.length ? calls[calls.length - 1][0] : { projects: [], repositories: [] }
}

describe('SystemSettingsView banner management', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  afterEach(() => {
    mountedWrappers.splice(0).forEach((wrapper) => wrapper.unmount())
    vi.restoreAllMocks()
  })

  it('lists every stored banner with the state that matters', async () => {
    const { wrapper } = await mountView([
      banner({
        id: 'a',
        content: 'Freeze on Friday',
        level: 'warning',
        priority: 4,
        enabled: false,
        start_date: START,
      }),
      banner({ id: 'b', content: 'Shipped', level: 'success' }),
    ], noTargets(), 'appearance')

    const rows = wrapper.findAll('.el-table__row')
    expect(rows).toHaveLength(2)

    expect(rows[0].text()).toContain('Freeze on Friday')
    expect(rows[0].text()).toContain(messages.bannerLevelWarning)
    expect(rows[0].text()).toContain(enMessages.common.disabled)
    expect(rows[0].text()).toContain(dayjs(START).format('YYYY-MM-DD HH:mm'))
    expect(rows[0].text()).toContain('4')

    expect(rows[1].text()).toContain(messages.bannerLevelSuccess)
    // No bound at all reads as always on.
    expect(rows[1].text()).toContain(messages.bannerAlways)
  })

  it('says so when there is nothing to manage', async () => {
    const { wrapper } = await mountView([], noTargets(), 'appearance')

    expect(wrapper.findAll('.el-table__row')).toHaveLength(0)
    expect(wrapper.text()).toContain(messages.bannerEmpty)
  })

  it('adds a banner from the dialog', async () => {
    const { wrapper, dialog } = await mountView([], noTargets(), 'appearance')

    await wrapper.find('[data-test="banner-add"]').trigger('click')
    await dialog().find('textarea').setValue('New notice')
    await dialog().find('[data-test="banner-save"]').trigger('click')
    await flushPromises()

    expect(lastSent()).toHaveLength(1)
    expect(lastSent()[0]).toMatchObject({ content: 'New notice' })
    // The saved banner is on the page now, without reopening anything.
    expect(wrapper.findAll('.el-table__row')).toHaveLength(1)
  })

  it('opens one banner for editing and saves it back', async () => {
    const { wrapper, dialog } = await mountView([banner({ id: 'a', content: 'Before' })], noTargets(), 'appearance')

    await wrapper.find('[data-test="banner-edit"]').trigger('click')
    const textarea = dialog().find('textarea')
    expect((textarea.element as HTMLTextAreaElement).value).toBe('Before')

    await textarea.setValue('After')
    await dialog().find('[data-test="banner-save"]').trigger('click')
    await flushPromises()

    expect(lastSent()).toHaveLength(1)
    expect(lastSent()[0]).toMatchObject({ id: 'a', content: 'After' })
  })

  it('deletes the banner that was asked for, once confirmed', async () => {
    const confirm = vi.spyOn(ElMessageBox, 'confirm').mockResolvedValue('confirm' as any)
    const { wrapper } = await mountView([
      banner({ id: 'a', content: 'Keep' }),
      banner({ id: 'b', content: 'Drop' }),
    ], noTargets(), 'appearance')

    await wrapper.findAll('[data-test="banner-remove"]')[1].trigger('click')
    await flushPromises()

    expect(confirm).toHaveBeenCalled()
    expect(lastSent().map((item) => item.content)).toEqual(['Keep'])
    expect(wrapper.findAll('.el-table__row')).toHaveLength(1)
  })

  it('leaves everything alone when the delete is dismissed', async () => {
    vi.spyOn(ElMessageBox, 'confirm').mockRejectedValue('dismissed')
    const { wrapper } = await mountView([banner({ id: 'a', content: 'Still here' })], noTargets(), 'appearance')

    await wrapper.find('[data-test="banner-remove"]').trigger('click')
    await flushPromises()

    expect(rbacApi.updateBanner).not.toHaveBeenCalled()
    expect(wrapper.findAll('.el-table__row')).toHaveLength(1)
  })

  it('flips one banner on or off from the list, leaving the others alone', async () => {
    const { wrapper } = await mountView([
      banner({ id: 'a', content: 'Notice', enabled: true }),
      banner({ id: 'b', content: 'Other', enabled: true }),
    ], noTargets(), 'appearance')

    await wrapper.findAll('[data-test="banner-enabled"] input')[0].setValue(false)
    await flushPromises()

    expect(lastSent().map((item) => [item.id, item.enabled])).toEqual([
      ['a', false],
      ['b', true],
    ])
  })

  it('leaves the switch where it was when the write fails', async () => {
    // The view logs the failure; that noise is not what this test is about.
    vi.spyOn(console, 'error').mockImplementation(() => {})
    const { wrapper } = await mountView([banner({ id: 'a', content: 'Notice', enabled: true })], noTargets(), 'appearance')
    vi.mocked(rbacApi.updateBanner).mockRejectedValue(new Error('nope'))

    await wrapper.find('[data-test="banner-enabled"] input').setValue(false)
    await flushPromises()

    // The switch reports the stored state, not the click that failed to save.
    expect(wrapper.findComponent({ name: 'ElSwitch' }).props('modelValue')).toBe(true)
  })

  it('will not save a banner without a message', async () => {
    const { wrapper, dialog } = await mountView([], noTargets(), 'appearance')

    await wrapper.find('[data-test="banner-add"]').trigger('click')
    await dialog().find('[data-test="banner-save"]').trigger('click')
    await flushPromises()

    expect(rbacApi.updateBanner).not.toHaveBeenCalled()
  })
})

describe('SystemSettingsView Confluence publishing targets', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  afterEach(() => {
    mountedWrappers.splice(0).forEach((wrapper) => wrapper.unmount())
    vi.restoreAllMocks()
  })

  it('shows what each repository resolves to and which level decided it', async () => {
    const { wrapper } = await mountView(
      [],
      noTargets({
        projects: [
          {
            project_key: 'PROJ',
            space_key: 'PROJSPACE',
            parent_page_id: '',
            enabled: null,
            auto_sync: false,
          },
        ],
        repositories: [
          {
            project_key: 'PROJ',
            repository_slug: 'api',
            space_key: '',
            parent_page_id: '555',
            enabled: null,
            auto_sync: null,
          },
        ],
        resolved: [
          resolvedRow({
            repository_slug: 'api',
            app_name: 'API',
            space_key: 'PROJSPACE',
            parent_page_id: '555',
            space_source: 'project',
            parent_source: 'repository',
            // Published, but left out of the automatic path by its project.
            auto_sync: false,
            auto_sync_source: 'project',
            configured: true,
          }),
          resolvedRow({ repository_slug: 'web', app_name: 'Web' }),
          resolvedRow({
            repository_slug: 'unset',
            app_name: 'Unset',
            space_key: '',
            configured: true,
          }),
        ],
      }),
      'integration'
    )

    // The instance defaults are on the page, so the fallback has a visible floor.
    expect(wrapper.text()).toContain('https://confluence.local')
    expect(wrapper.text()).toContain(messages.confluenceCredentialsReady)
    // The switch is shown for what it is: the automatic path, and its ceiling.
    expect(wrapper.text()).toContain(messages.confluenceAutoSyncCeiling)

    const rows = wrapper.findAll('[data-test="confluence-repositories"] .el-table__row')
    expect(rows).toHaveLength(3)

    // The value in use, and the level it came from, side by side.
    expect(rows[0].text()).toContain('PROJSPACE')
    expect(rows[0].text()).toContain(messages.confluenceSourceProject)
    expect(rows[0].text()).toContain('555')
    expect(rows[0].text()).toContain(messages.confluenceSourceRepository)
    expect(rows[1].text()).toContain(messages.confluenceSourceInstance)
    // A repository with no space anywhere is called out rather than left blank.
    expect(rows[2].text()).toContain(messages.confluenceNoSpace)

    // Published, but not by itself: the two switches are separate columns, and the
    // one that decided each of them is named beside it.
    const autoCell = rows[0].findAll('td')[4].text()
    expect(autoCell).toContain(enMessages.common.disabled)
    expect(autoCell).toContain(messages.confluenceSourceProject)
    expect(rows[0].findAll('td')[3].text()).toContain(enMessages.common.enabled)
    // The repository that says nothing of its own takes both from the instance.
    expect(rows[1].findAll('td')[4].text()).toContain(enMessages.common.enabled)
    expect(rows[1].findAll('td')[4].text()).toContain(messages.confluenceSourceInstance)
  })

  it('does not report a switch for a repository that is never published', async () => {
    const { wrapper } = await mountView(
      [],
      noTargets({
        resolved: [
          resolvedRow({
            repository_slug: 'internal-lib',
            // Taken out of Confluence entirely by its project.
            enabled: false,
            enabled_source: 'project',
          }),
        ],
      }),
      'integration'
    )

    const cells = wrapper
      .find('[data-test="confluence-repositories"] .el-table__row')
      .findAll('td')
      .map((cell) => cell.text())

    expect(cells[3]).toContain(enMessages.common.disabled)
    expect(cells[3]).toContain(messages.confluenceSourceProject)
    // Nothing syncs by itself where nothing is written at all, so the column beside
    // it reports no switch rather than one that could not apply.
    expect(cells[4]).toBe('—')
  })

  it('lists the project defaults and what each of them decides', async () => {
    const { wrapper } = await mountView(
      [],
      noTargets({
        projects: [
          {
            project_key: 'PROJ',
            space_key: 'PROJSPACE',
            parent_page_id: '',
            enabled: null,
            auto_sync: null,
          },
          { project_key: 'OTHER', space_key: '', parent_page_id: '', enabled: false, auto_sync: null },
          { project_key: 'THIRD', space_key: '', parent_page_id: '', enabled: null, auto_sync: false },
        ],
      }),
      'integration'
    )

    const rows = wrapper.findAll('[data-test="confluence-projects"] .el-table__row')
    expect(rows).toHaveLength(3)
    expect(rows[0].text()).toContain('PROJSPACE')
    // A field the project says nothing about reads as inherited, not as empty.
    expect(rows[0].text()).toContain(messages.confluenceInherit)
    expect(rows[1].text()).toContain(enMessages.common.disabled)

    // Listed apart, so "does not publish" and "publishes only when asked" are not
    // read as the same thing.
    const cells = rows[2].findAll('td').map((cell) => cell.text())
    expect(cells[3]).toContain(messages.confluenceInherit)
    expect(cells[4]).toContain(enMessages.common.disabled)
  })

  it('says so when no project has a default of its own', async () => {
    const { wrapper } = await mountView([], noTargets(), 'integration')

    expect(wrapper.text()).toContain(messages.confluenceProjectsEmpty)
  })

  it('adds a project default, sending only what the dialog decided', async () => {
    const { wrapper, targetDialog } = await mountView([], noTargets({ resolved: [resolvedRow()] }), 'integration')

    await wrapper.find('[data-test="confluence-project-add"]').trigger('click')
    await targetDialog().findComponent({ name: 'ElSelect' }).setValue('PROJ')
    await targetDialog().find('[data-test="confluence-target-space-override"] input').setValue(true)
    await targetDialog().find('[data-test="confluence-target-space"]').setValue('PROJSPACE')
    await targetDialog().find('[data-test="confluence-target-save"]').trigger('click')
    await flushPromises()

    // The parent page and both switches are left out of the entry entirely, which
    // is exactly what makes them fall through to the level above.
    expect(lastTargets()).toEqual({
      projects: [
        {
          project_key: 'PROJ',
          space_key: 'PROJSPACE',
          parent_page_id: '',
          enabled: null,
          auto_sync: null,
        },
      ],
      repositories: [],
    })
    expect(wrapper.findAll('[data-test="confluence-projects"] .el-table__row')).toHaveLength(1)
  })

  it('overrides one repository without touching its project', async () => {
    const { wrapper, targetDialog } = await mountView(
      [],
      noTargets({
        projects: [
          {
            project_key: 'PROJ',
            space_key: 'PROJSPACE',
            parent_page_id: '',
            enabled: null,
            auto_sync: null,
          },
        ],
        resolved: [resolvedRow({ space_key: 'PROJSPACE', space_source: 'project' })],
      }),
      'integration'
    )

    await wrapper.find('[data-test="confluence-repository-edit"]').trigger('click')
    await targetDialog()
      .find('[data-test="confluence-target-parent-override"] input')
      .setValue(true)
    await targetDialog().find('[data-test="confluence-target-parent"]').setValue('555')
    await targetDialog().find('[data-test="confluence-target-save"]').trigger('click')
    await flushPromises()

    expect(lastTargets()).toEqual({
      projects: [
        {
          project_key: 'PROJ',
          space_key: 'PROJSPACE',
          parent_page_id: '',
          enabled: null,
          auto_sync: null,
        },
      ],
      repositories: [
        {
          project_key: 'PROJ',
          repository_slug: 'my-repo',
          space_key: '',
          parent_page_id: '555',
          enabled: null,
          auto_sync: null,
        },
      ],
    })
  })

  it('reopens a stored target with its switches where they were left', async () => {
    const { wrapper, targetDialog } = await mountView(
      [],
      noTargets({
        projects: [
          {
            project_key: 'PROJ',
            space_key: 'PROJSPACE',
            parent_page_id: '9',
            enabled: false,
            auto_sync: false,
          },
        ],
      }),
      'integration'
    )

    await wrapper.find('[data-test="confluence-project-edit"]').trigger('click')

    // Both fields are decisions of this level, so both open filled in. An el-input
    // carries its attributes on the input itself, hence no `input` descendant.
    const space = targetDialog().find('[data-test="confluence-target-space"]')
    const parent = targetDialog().find('[data-test="confluence-target-parent"]')
    expect((space.element as HTMLInputElement).value).toBe('PROJSPACE')
    expect((parent.element as HTMLInputElement).value).toBe('9')

    // And both switches open on what they were left as, which is what makes an
    // explicit "off" tellable from an inherited one.
    const chosen = (test: string) =>
      targetDialog()
        .findAll(`[data-test="${test}"] input`)
        .filter((input) => (input.element as HTMLInputElement).checked)
        .map((input) => (input.element as HTMLInputElement).value)
    expect(chosen('confluence-target-publish')).toEqual(['off'])
    expect(chosen('confluence-target-auto-sync')).toEqual(['off'])
  })

  it('refuses a target that decides nothing', async () => {
    const warn = vi.spyOn(ElMessage, 'warning')
    const { wrapper, targetDialog } = await mountView([], noTargets({ resolved: [resolvedRow()] }), 'integration')

    await wrapper.find('[data-test="confluence-project-add"]').trigger('click')
    await targetDialog().findComponent({ name: 'ElSelect' }).setValue('PROJ')
    await targetDialog().find('[data-test="confluence-target-save"]').trigger('click')
    await flushPromises()

    expect(warn).toHaveBeenCalledWith(messages.confluenceTargetEmpty)
    expect(rbacApi.updateConfluenceTargets).not.toHaveBeenCalled()
  })

  it('refuses a parent page that is not a number', async () => {
    const warn = vi.spyOn(ElMessage, 'warning')
    const { wrapper, targetDialog } = await mountView([], noTargets({ resolved: [resolvedRow()] }), 'integration')

    await wrapper.find('[data-test="confluence-project-add"]').trigger('click')
    await targetDialog().findComponent({ name: 'ElSelect' }).setValue('PROJ')
    await targetDialog()
      .find('[data-test="confluence-target-parent-override"] input')
      .setValue(true)
    await targetDialog().find('[data-test="confluence-target-parent"]').setValue('page-1')
    await targetDialog().find('[data-test="confluence-target-save"]').trigger('click')
    await flushPromises()

    expect(warn).toHaveBeenCalledWith(messages.confluenceParentInvalid)
    expect(rbacApi.updateConfluenceTargets).not.toHaveBeenCalled()
  })

  it('removes a project default once confirmed', async () => {
    vi.spyOn(ElMessageBox, 'confirm').mockResolvedValue('confirm' as any)
    const { wrapper } = await mountView(
      [],
      noTargets({
        projects: [
          {
            project_key: 'PROJ',
            space_key: 'PROJSPACE',
            parent_page_id: '',
            enabled: null,
            auto_sync: null,
          },
        ],
      }),
      'integration'
    )

    await wrapper.find('[data-test="confluence-project-remove"]').trigger('click')
    await flushPromises()

    expect(lastTargets()).toEqual({ projects: [], repositories: [] })
    expect(wrapper.findAll('[data-test="confluence-projects"] .el-table__row')).toHaveLength(0)
  })

  it('clears a repository override so that it falls back again', async () => {
    vi.spyOn(ElMessageBox, 'confirm').mockResolvedValue('confirm' as any)
    const { wrapper } = await mountView(
      [],
      noTargets({
        repositories: [
          {
            project_key: 'PROJ',
            repository_slug: 'my-repo',
            space_key: 'OWN',
            parent_page_id: '',
            enabled: null,
            auto_sync: null,
          },
        ],
        resolved: [resolvedRow({ space_key: 'OWN', space_source: 'repository', configured: true })],
      }),
      'integration'
    )

    await wrapper.find('[data-test="confluence-repository-clear"]').trigger('click')
    await flushPromises()

    expect(lastTargets()).toEqual({ projects: [], repositories: [] })
  })

  it('leaves the configuration alone when a removal is dismissed', async () => {
    vi.spyOn(ElMessageBox, 'confirm').mockRejectedValue('dismissed')
    const { wrapper } = await mountView(
      [],
      noTargets({
        projects: [
          {
            project_key: 'PROJ',
            space_key: 'PROJSPACE',
            parent_page_id: '',
            enabled: null,
            auto_sync: null,
          },
        ],
      }),
      'integration'
    )

    await wrapper.find('[data-test="confluence-project-remove"]').trigger('click')
    await flushPromises()

    expect(rbacApi.updateConfluenceTargets).not.toHaveBeenCalled()
  })

  it('filters the repository list down to what is typed', async () => {
    const { wrapper } = await mountView(
      [],
      noTargets({
        resolved: [
          resolvedRow({ repository_slug: 'api', app_name: 'API' }),
          resolvedRow({ repository_slug: 'web', app_name: 'Web' }),
        ],
      }),
      'integration'
    )

    await wrapper.find('.target-search input').setValue('web')
    await flushPromises()

    const rows = wrapper.findAll('[data-test="confluence-repositories"] .el-table__row')
    expect(rows).toHaveLength(1)
    expect(rows[0].text()).toContain('web')
  })

  it('switches the automatic path off without touching publishing', async () => {
    const { wrapper, targetDialog } = await mountView([], noTargets({ resolved: [resolvedRow()] }), 'integration')

    await wrapper.find('[data-test="confluence-project-add"]').trigger('click')
    await targetDialog().findComponent({ name: 'ElSelect' }).setValue('PROJ')
    await targetDialog()
      .find('[data-test="confluence-target-auto-sync"] input[value="off"]')
      .setValue()
    await targetDialog().find('[data-test="confluence-target-save"]').trigger('click')
    await flushPromises()

    // Publishing is left inherited and the automatic path is off: the repository is
    // written when asked, and never by itself.
    expect(lastTargets()).toEqual({
      projects: [
        {
          project_key: 'PROJ',
          space_key: '',
          parent_page_id: '',
          enabled: null,
          auto_sync: false,
        },
      ],
      repositories: [],
    })
  })

  it('stops publishing without deciding the automatic path', async () => {
    const { wrapper, targetDialog } = await mountView([], noTargets({ resolved: [resolvedRow()] }), 'integration')

    await wrapper.find('[data-test="confluence-project-add"]').trigger('click')
    await targetDialog().findComponent({ name: 'ElSelect' }).setValue('PROJ')
    await targetDialog().find('[data-test="confluence-target-publish"] input[value="off"]').setValue()
    await targetDialog().find('[data-test="confluence-target-save"]').trigger('click')
    await flushPromises()

    // The other way round: off means never written, so the automatic path is not
    // decided here at all - it makes no difference to a repository that is out.
    expect(lastTargets()).toEqual({
      projects: [
        {
          project_key: 'PROJ',
          space_key: '',
          parent_page_id: '',
          enabled: false,
          auto_sync: null,
        },
      ],
      repositories: [],
    })
  })

  it('lets an admin manage system-wide email switches and test delivery', async () => {
    const { wrapper } = await mountView([], noTargets(), 'notification')

    expect(wrapper.text()).toContain(messages.notificationPreferences)
    expect(wrapper.findAll('.notification-preference-item')).toHaveLength(1)

    await wrapper.find('.notification-preference-item input').setValue(false)
    await flushPromises()

    const actions = wrapper.findAll('.notification-preference-actions button')
    const save = actions.find((button) => button.text() === enMessages.common.save)
    await save!.trigger('click')
    await flushPromises()

    expect(rbacApi.updateNotificationPreferences).toHaveBeenCalledWith({
      pat_expiry: notificationFlags({ email_enabled: false }),
    })

    const testEmail = actions.find(
      (button) => button.text() === enMessages.notifications.send_test_email
    )
    await testEmail!.trigger('click')
    await flushPromises()

    expect(notificationsApi.sendTestNotification).toHaveBeenCalledWith(
      expect.objectContaining({ channel: 'email' })
    )
  })

  it('says when the test notification was created but no email went out', async () => {
    vi.mocked(notificationsApi.sendTestNotification).mockResolvedValueOnce({
      email_status: 'skipped',
      email_detail: 'no email provider is configured',
    } as any)
    const warn = vi.spyOn(ElMessage, 'warning')

    const { wrapper } = await mountView([], noTargets(), 'notification')
    const testEmail = wrapper
      .findAll('.notification-preference-actions button')
      .find((button) => button.text() === enMessages.notifications.send_test_email)
    await testEmail!.trigger('click')
    await flushPromises()

    expect(warn).toHaveBeenCalledWith(
      enMessages.notifications.test_email_not_sent.replace(
        '{reason}',
        'no email provider is configured'
      )
    )
  })
})

describe('SystemSettingsView email delivery', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  afterEach(() => {
    mountedWrappers.splice(0).forEach((wrapper) => wrapper.unmount())
    vi.restoreAllMocks()
  })

  it('shows the saved call document as indented JSON', async () => {
    const { wrapper } = await mountView([], noTargets(), 'notification')
    const editor = wrapper.find('[data-test="email-delivery-editor"]')

    expect((editor.element as HTMLTextAreaElement).value).toBe(
      JSON.stringify(emailDeliverySettings().delivery, null, 2)
    )
    expect(wrapper.text()).toContain(messages.emailDeliveryFromEnv)
  })

  it('reports invalid JSON and refuses to save it', async () => {
    const { wrapper } = await mountView([], noTargets(), 'notification')

    await wrapper.find('[data-test="email-delivery-editor"]').setValue('{"url": }')
    await flushPromises()

    const error = wrapper.find('[data-test="email-delivery-error"]')
    expect(error.exists()).toBe(true)
    expect(error.text()).toContain('Invalid JSON')
    expect(wrapper.find('[data-test="email-delivery-save"]').attributes('disabled')).toBeDefined()

    await wrapper.find('[data-test="email-delivery-save"]').trigger('click')
    await flushPromises()
    expect(rbacApi.updateEmailDelivery).not.toHaveBeenCalled()
  })

  it('saves the draft and reports it as the saved configuration', async () => {
    const { wrapper } = await mountView([], noTargets(), 'notification')

    await wrapper
      .find('[data-test="email-delivery-editor"]')
      .setValue('{"url":"https://example.test"}')
    await wrapper.find('[data-test="email-delivery-save"]').trigger('click')
    await flushPromises()

    expect(rbacApi.updateEmailDelivery).toHaveBeenCalledWith({ url: 'https://example.test' })
    expect(wrapper.text()).toContain(messages.emailDeliveryCustom)
  })

  it('formats the draft in place', async () => {
    const { wrapper } = await mountView([], noTargets(), 'notification')
    const editor = wrapper.find('[data-test="email-delivery-editor"]')

    await editor.setValue('{"url":"https://example.test","method":"POST"}')
    await wrapper.find('[data-test="email-delivery-format"]').trigger('click')

    expect((editor.element as HTMLTextAreaElement).value).toBe(
      JSON.stringify({ url: 'https://example.test', method: 'POST' }, null, 2)
    )
  })

  it('asks before restoring the environment defaults', async () => {
    const confirm = vi.spyOn(ElMessageBox, 'confirm').mockResolvedValue('confirm' as any)
    const { wrapper } = await mountView([], noTargets(), 'notification')

    await wrapper.find('[data-test="email-delivery-reset"]').trigger('click')
    await flushPromises()

    expect(confirm).toHaveBeenCalled()
    expect(rbacApi.resetEmailDelivery).toHaveBeenCalled()
  })

  it('leaves the saved document alone when the restore is dismissed', async () => {
    vi.spyOn(ElMessageBox, 'confirm').mockRejectedValue('dismissed')
    const { wrapper } = await mountView([], noTargets(), 'notification')

    await wrapper.find('[data-test="email-delivery-reset"]').trigger('click')
    await flushPromises()

    expect(rbacApi.resetEmailDelivery).not.toHaveBeenCalled()
  })
})

describe('SystemSettingsView section navigation', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  afterEach(() => {
    mountedWrappers.splice(0).forEach((wrapper) => wrapper.unmount())
    vi.restoreAllMocks()
  })

  it('opens on the general section and only mounts the active section', async () => {
    const { wrapper } = await mountView([])

    expect(wrapper.find('[data-test="settings-nav-general"]').attributes('aria-current')).toBe('page')
    expect(wrapper.text()).toContain(messages.registrationEnabled)
    expect(wrapper.find('[data-test="banner-add"]').exists()).toBe(false)
    expect(wrapper.find('[data-test="email-delivery-editor"]').exists()).toBe(false)
    expect(wrapper.find('[data-test="confluence-repositories"]').exists()).toBe(false)
  })

  it('switches section and records it in the URL query', async () => {
    const { wrapper, router } = await mountView([])

    await wrapper.find('[data-test="settings-nav-appearance"]').trigger('click')
    await flushPromises()

    expect(router.currentRoute.value.query.section).toBe('appearance')
    expect(wrapper.find('[data-test="settings-nav-appearance"]').attributes('aria-current')).toBe('page')
    expect(wrapper.find('[data-test="banner-add"]').exists()).toBe(true)
    expect(wrapper.text()).not.toContain(messages.registrationEnabled)
  })

  it('falls back to the general section when the URL names an unknown section', async () => {
    const { wrapper } = await mountView([], noTargets(), 'unknown')

    expect(wrapper.find('[data-test="settings-nav-general"]').attributes('aria-current')).toBe('page')
    expect(wrapper.text()).toContain(messages.registrationEnabled)
  })

  it('opens the section named in the URL', async () => {
    const { wrapper } = await mountView([], noTargets(), 'integration')

    expect(wrapper.find('[data-test="settings-nav-integration"]').attributes('aria-current')).toBe('page')
    expect(wrapper.find('[data-test="confluence-repositories"]').exists()).toBe(true)
  })

  it('shows a dirty marker and asks before leaving unsaved notification changes', async () => {
    const confirm = vi.spyOn(ElMessageBox, 'confirm').mockRejectedValueOnce('dismissed')
    const { wrapper, router } = await mountView([], noTargets(), 'notification')

    await wrapper
      .find('[data-test="email-delivery-editor"]')
      .setValue('{"url":"https://example.test"}')
    await flushPromises()
    expect(wrapper.find('[data-test="settings-nav-dirty-notification"]').exists()).toBe(true)

    await wrapper.find('[data-test="settings-nav-general"]').trigger('click')
    await flushPromises()
    expect(confirm).toHaveBeenCalledWith(
      messages.unsavedChangesConfirm,
      messages.unsavedChangesTitle,
      expect.objectContaining({ confirmButtonText: messages.unsavedChangesLeave })
    )
    expect(router.currentRoute.value.query.section).toBe('notification')
    expect(wrapper.find('[data-test="email-delivery-editor"]').exists()).toBe(true)

    confirm.mockResolvedValueOnce('confirm' as any)
    await wrapper.find('[data-test="settings-nav-general"]').trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.query.section).toBe('general')
    expect(wrapper.find('[data-test="settings-nav-dirty-notification"]').exists()).toBe(false)

    await wrapper.find('[data-test="settings-nav-notification"]').trigger('click')
    await flushPromises()
    expect(
      (wrapper.find('[data-test="email-delivery-editor"]').element as HTMLTextAreaElement).value
    ).toBe(JSON.stringify(emailDeliverySettings().delivery, null, 2))
  })

  it('summarizes each section status in the navigation', async () => {
    const { wrapper } = await mountView(
      [banner({ id: 'a', content: 'Live', enabled: true })],
      noTargets(),
      'general'
    )
    const nav = (key: string) => wrapper.find(`[data-test="settings-nav-${key}"]`).text()

    expect(nav('general')).toContain(enMessages.common.enabled)
    expect(nav('llm')).toContain(enMessages.common.disabled)
    expect(nav('notification')).toContain(
      messages.sectionNotificationStatus.replace('{on}', '1').replace('{total}', '1')
    )
    expect(nav('appearance')).toContain(messages.sectionBannerActive.replace('{count}', '1'))
    expect(nav('integration')).toContain(messages.confluenceCredentialsReady)
  })
})

describe('SystemSettingsView LLM feature settings', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  afterEach(() => {
    mountedWrappers.splice(0).forEach((wrapper) => wrapper.unmount())
    vi.restoreAllMocks()
  })

  it('shows the base LLM and both feature cards', async () => {
    const { wrapper } = await mountView([], noTargets(), 'llm')

    expect(wrapper.text()).toContain(messages.llmBase)
    expect(wrapper.text()).toContain(messages.llmPageAgent)
    expect(wrapper.text()).toContain(messages.llmReleaseNoteSummary)
    expect(wrapper.find('[data-test="llm-feature-enabled-page_agent"]').exists()).toBe(true)
    expect(wrapper.find('[data-test="llm-feature-enabled-release_note_summary"]').exists()).toBe(
      true
    )
  })

  it('saves base and feature changes independently', async () => {
    const { wrapper } = await mountView([], noTargets(), 'llm')

    await wrapper.find('[data-test="llm-base-enabled"] input').setValue(true)
    await flushPromises()
    expect(rbacApi.updateLlmConfig).toHaveBeenCalledWith({ enabled: true })

    vi.mocked(rbacApi.updateLlmConfig).mockClear()
    await wrapper.find('[data-test="llm-feature-enabled-page_agent"] input').setValue(true)
    await flushPromises()
    expect(rbacApi.updateLlmConfig).toHaveBeenCalledWith({
      features: { page_agent: { enabled: true } },
    })

    vi.mocked(rbacApi.updateLlmConfig).mockClear()
    await wrapper.find('[data-test="llm-feature-use-base-release_note_summary"] input').setValue(false)
    await flushPromises()
    expect(rbacApi.updateLlmConfig).toHaveBeenCalledWith({
      features: { release_note_summary: { use_base: false } },
    })
  })

  it('shows and saves custom connection fields when a feature does not use the base', async () => {
    const custom = llmSettingsResponse({
      features: {
        page_agent: llmFeature({
          use_base: false,
          model: 'custom-model',
          base_url: 'https://custom.local/v1',
          api_key_override: true,
          effective: {
            enabled: true,
            model: 'custom-model',
            base_url: 'https://custom.local/v1',
            has_api_key: false,
          },
        }),
        release_note_summary: llmFeature(),
      },
    })
    const { wrapper } = await mountView([], noTargets(), 'llm', custom)

    const model = wrapper.find('[data-test="llm-feature-model-page_agent"]')
    expect((model.element as HTMLInputElement).value).toBe('custom-model')
    expect(wrapper.find('[data-test="llm-feature-model-release_note_summary"]').exists()).toBe(
      false
    )

    await model.setValue('another-model')
    await model.trigger('blur')
    await flushPromises()
    expect(rbacApi.updateLlmConfig).toHaveBeenCalledWith({
      features: { page_agent: { model: 'another-model' } },
    })

    vi.mocked(rbacApi.updateLlmConfig).mockClear()
    const apiKey = wrapper.find('[data-test="llm-feature-api-key-page_agent"]')
    await apiKey.setValue('sk-feature')
    await apiKey.trigger('blur')
    await flushPromises()
    expect(rbacApi.updateLlmConfig).toHaveBeenCalledWith({
      features: { page_agent: { api_key: 'sk-feature', api_key_override: true } },
    })
  })
})
