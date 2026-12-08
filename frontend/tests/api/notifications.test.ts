import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('@/utils/request', () => ({
  default: {
    get: vi.fn(),
    post: vi.fn(),
    put: vi.fn(),
    delete: vi.fn(),
  },
}))

import request from '@/utils/request'
import { notificationsApi } from '@/api/notifications'

/**
 * Single notifications live under `/notifications/items/{id}`: that literal
 * segment is what keeps the endpoint from shadowing the collection's own
 * sub-paths (`/stats`, ...). These assertions pin the URLs the app actually
 * asks for, so the two sides cannot drift apart. Preference settings moved to
 * the admin settings API.
 */
describe('notifications api paths', () => {
  beforeEach(() => {
    vi.mocked(request.get).mockReset()
    vi.mocked(request.post).mockReset()
    vi.mocked(request.put).mockReset()
    vi.mocked(request.delete).mockReset()
  })

  it('keeps the collection endpoints on their own literal paths', () => {
    notificationsApi.getNotifications({ page: 1, page_size: 100 })
    notificationsApi.getUnreadCount()
    notificationsApi.getStats()
    notificationsApi.markAllAsRead()
    notificationsApi.sendTestNotification({ title: 'hello', channel: 'email' })

    expect(vi.mocked(request.get).mock.calls.map(([url]) => url)).toEqual([
      '/notifications/',
      '/notifications/unread-count',
      '/notifications/stats',
    ])
    expect(vi.mocked(request.post).mock.calls.map(([url]) => url)).toEqual([
      '/notifications/read-all',
      '/notifications/test',
    ])
    expect(vi.mocked(request.post).mock.calls[1][1]).toEqual({
      title: 'hello',
      channel: 'email',
    })
  })

  it('addresses a single notification through the items segment', () => {
    notificationsApi.getNotificationById(7)
    notificationsApi.markAsRead(7)
    notificationsApi.deleteNotification(7)

    expect(request.get).toHaveBeenCalledWith('/notifications/items/7')
    expect(request.post).toHaveBeenCalledWith('/notifications/items/7/read')
    expect(request.delete).toHaveBeenCalledWith('/notifications/items/7')
  })
})
