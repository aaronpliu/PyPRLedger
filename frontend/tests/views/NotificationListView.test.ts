import { describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import ElementPlus from 'element-plus'
import { createI18n } from 'vue-i18n'
import enMessages from '@/locales/en.json'
import type { Notification } from '@/api/notifications'
import NotificationListView from '@/views/notifications/NotificationListView.vue'

const api = vi.hoisted(() => ({
  getNotifications: vi.fn(),
  getStats: vi.fn(),
  markAsRead: vi.fn(),
  markAllAsRead: vi.fn(),
  deleteNotification: vi.fn(),
  push: vi.fn(),
}))

vi.mock('@/api/notifications', () => ({
  notificationsApi: {
    getNotifications: api.getNotifications,
    getStats: api.getStats,
    markAsRead: api.markAsRead,
    markAllAsRead: api.markAllAsRead,
    deleteNotification: api.deleteNotification,
  },
}))

vi.mock('vue-router', () => ({ useRouter: () => ({ push: api.push }) }))

/* eslint-disable @typescript-eslint/no-explicit-any */
type AnyWrapper = any

function notification(patch: Partial<Notification>): Notification {
  return {
    id: 1,
    user_id: 'alice',
    type: 'system_alert',
    title: 'A notification',
    message: 'Something happened',
    is_read: false,
    priority: 'normal',
    channel: 'in_app',
    created_at: new Date().toISOString(),
    ...patch,
  }
}

function list(items: Notification[]) {
  return { items, total: items.length, page: 1, page_size: 20 }
}

function stats(unread: number, total: number) {
  return { unread_count: unread, total_count: total, by_priority: {}, by_type: {} }
}

function mountView() {
  const i18n = createI18n({ legacy: false, locale: 'en', messages: { en: enMessages } })
  return mount(NotificationListView, { global: { plugins: [ElementPlus, i18n] } })
}

describe('NotificationListView', () => {
  it('shows the unread queue and folds read cards away by priority', async () => {
    api.getNotifications.mockResolvedValue(
      list([
        notification({ id: 1, priority: 'urgent', title: 'Deploy now' }),
        notification({ id: 2, priority: 'high', title: 'Old news', is_read: true }),
        notification({ id: 3, priority: 'normal', title: 'Worth a look' }),
      ]),
    )
    api.getStats.mockResolvedValue(stats(2, 3))

    const wrapper = mountView()
    await flushPromises()

    // Only what still needs doing is on the board
    expect(wrapper.findAll('.notif-card')).toHaveLength(2)
    expect(wrapper.text()).not.toContain('Old news')

    const urgent = wrapper.find('.column-urgent')
    const high = wrapper.find('.column-high')
    expect(urgent.find('.column-count').text()).toBe('1')
    expect(urgent.find('.column-unread').text()).toBe('1')
    // A column whose cards are all read still accounts for them
    expect(high.find('.column-count').text()).toBe('1')
    expect(high.find('.column-unread').exists()).toBe(false)

    const fold = high.find('.read-divider')
    expect(fold.text()).toContain('Read')
    expect(fold.find('.read-divider-count').text()).toBe('1')

    await fold.trigger('click')
    expect(high.findAll('.notif-card')).toHaveLength(1)
    expect(high.find('.notif-card').classes()).toContain('is-read')
    expect(high.text()).toContain('Old news')

    wrapper.unmount()
  })

  it('moves a card under the fold as soon as it is acknowledged', async () => {
    const unread = notification({ id: 5, priority: 'urgent', title: 'Deploy now' })
    api.getNotifications
      .mockResolvedValueOnce(list([unread]))
      .mockResolvedValueOnce(list([{ ...unread, is_read: true }]))
    api.getStats.mockResolvedValue(stats(0, 1))
    api.markAsRead.mockResolvedValue({ ...unread, is_read: true })

    const wrapper = mountView()
    await flushPromises()

    const urgent = wrapper.find('.column-urgent')
    expect(urgent.findAll('.notif-card')).toHaveLength(1)
    expect(urgent.find('.read-divider').exists()).toBe(false)

    await urgent.findAll('.card-actions button')[0].trigger('click')
    await flushPromises()

    expect(api.markAsRead).toHaveBeenCalledWith(5)
    expect(urgent.findAll('.notif-card')).toHaveLength(0)
    expect(urgent.find('.read-divider').text()).toContain('1')

    wrapper.unmount()
  })

  it('leaves a column of handled cards behind a fold that opens on click', async () => {
    api.getNotifications.mockResolvedValue(
      list([notification({ id: 7, priority: 'low', title: 'Already handled', is_read: true })]),
    )
    api.getStats.mockResolvedValue(stats(0, 1))

    const wrapper = mountView()
    await flushPromises()

    const low = wrapper.find('.column-low')
    // The fold is closed while nothing asks for it; opening it is a click away
    expect(low.find('.read-divider').exists()).toBe(true)
    expect(low.findAll('.notif-card')).toHaveLength(0)

    await low.find('.read-divider').trigger('click')
    expect(low.findAll('.notif-card')).toHaveLength(1)

    wrapper.unmount()
  })
})
