import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import ElementPlus from 'element-plus'
import { createI18n } from 'vue-i18n'
import enMessages from '@/locales/en.json'
import type { NotificationPreference, NotificationPreferenceType } from '@/api/notifications'
import NotificationPreferenceView from '@/views/notifications/NotificationPreferenceView.vue'

const api = vi.hoisted(() => ({
  getPreferenceTypes: vi.fn(),
  getPreferences: vi.fn(),
  updatePreference: vi.fn(),
  sendTestNotification: vi.fn(),
}))

vi.mock('@/api/notifications', () => ({ notificationsApi: api }))

const types: NotificationPreferenceType[] = [
  {
    notification_type: 'review_assigned',
    default_in_app_enabled: true,
    default_email_enabled: true,
    default_slack_enabled: false,
  },
  {
    notification_type: 'pat_expiry',
    default_in_app_enabled: true,
    default_email_enabled: true,
    default_slack_enabled: false,
  },
  {
    notification_type: 'system_alert',
    default_in_app_enabled: true,
    default_email_enabled: true,
    default_slack_enabled: false,
  },
]

function saved(pref: Partial<NotificationPreference>): NotificationPreference {
  return {
    id: 1,
    user_id: 'alice',
    notification_type: 'review_assigned',
    channel_enabled: true,
    email_enabled: true,
    in_app_enabled: true,
    slack_enabled: false,
    updated_at: new Date().toISOString(),
    ...pref,
  }
}

function mountView() {
  const i18n = createI18n({ legacy: false, locale: 'en', messages: { en: enMessages } })
  return mount(NotificationPreferenceView, {
    global: { plugins: [ElementPlus, i18n] },
  })
}

describe('NotificationPreferenceView', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    api.getPreferenceTypes.mockResolvedValue(types)
    api.getPreferences.mockResolvedValue([
      saved({ notification_type: 'review_assigned', email_enabled: false }),
    ])
    api.updatePreference.mockResolvedValue(saved({}))
  })

  it('lists every configurable type, not just the rows already saved', async () => {
    const wrapper = mountView()
    await flushPromises()

    expect(wrapper.findAll('.preference-item')).toHaveLength(3)
    expect(wrapper.text()).toContain(enMessages.notifications.type_pat_expiry)
    expect(wrapper.text()).toContain(enMessages.notifications.type_system_alert)

    wrapper.unmount()
  })

  it('saves defaults for new types and keeps saved values for existing ones', async () => {
    const wrapper = mountView()
    await flushPromises()

    const save = wrapper.findAll('button').find((button) => button.text() === enMessages.common.save)
    expect(save).toBeDefined()
    await save!.trigger('click')
    await flushPromises()

    expect(api.updatePreference).toHaveBeenCalledTimes(3)
    expect(api.updatePreference).toHaveBeenCalledWith('review_assigned', {
      in_app_enabled: true,
      email_enabled: false,
      slack_enabled: false,
    })
    expect(api.updatePreference).toHaveBeenCalledWith('pat_expiry', {
      in_app_enabled: true,
      email_enabled: true,
      slack_enabled: false,
    })

    wrapper.unmount()
  })
})
