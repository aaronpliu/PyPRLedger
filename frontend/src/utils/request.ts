import axios from 'axios'
import type { AxiosError, AxiosInstance, AxiosResponse, InternalAxiosRequestConfig } from 'axios'
import { ElMessage } from 'element-plus'
import router from '@/router'
import i18n from '@/i18n'
import { useAuthStore } from '@/stores/auth'
import { beginProgress, endProgress } from '@/composables/useProgress'
import { confirmBackendDown, isNetworkFailure, markBackendAvailable } from '@/composables/useBackendAvailability'
import { CLIENT_DEVICE_HEADER, getClientDeviceHeader } from '@/utils/deviceInfo'

type RetryableRequestConfig = InternalAxiosRequestConfig & {
  _retry?: boolean
  _suppressGlobalError?: boolean
  /** Background traffic (heartbeats, polling) that never raises the progress bar. */
  _silent?: boolean
  /** The progress slot this request opened, closed again when it settles. */
  _progressId?: string
}

/** The envelope the backend answers errors with. */
type ErrorPayload = {
  error?: unknown
  message?: unknown
  detail?: unknown
}

const AUTH_EXCLUDED_PATHS = ['/auth/login', '/auth/register', '/auth/refresh', '/auth/logout']

// The requests the app makes on its own, with no reader waiting for an answer: a
// heartbeat or a poll should not flash the progress bar every few seconds.
const SILENT_REQUEST_PATHS = ['/auth/heartbeat', '/auth/refresh', '/notifications/unread-count']

// A blocked TLS handshake can leave a request hanging instead of failing at once.
// Auth requests sit on the critical path (startup, idle heartbeat, login), so a
// shorter ceiling keeps the reader from staring at a spinner for 30 seconds.
const AUTH_TIMEOUT_MS = 10000

function isSilentRequest(url?: string): boolean {
  return Boolean(url && SILENT_REQUEST_PATHS.some((path) => url.includes(path)))
}

// The backend localises its error messages from Accept-Language, so it has to be told
// the language the reader picked in the UI rather than the browser's own preference.
function currentLocale(): string {
  const { locale } = i18n.global as unknown as { locale: string | { value: string } }
  return typeof locale === 'string' ? locale : locale.value
}

function translate(key: string): string {
  const { t } = i18n.global as unknown as { t: (key: string) => string }
  return t(key)
}

/** What the backend said, in the language it was asked for, else a local fallback. */
function backendMessage(data: ErrorPayload | undefined, fallbackKey: string): string {
  if (data) {
    if (typeof data.message === 'string' && data.message.trim()) {
      return data.message
    }
    if (typeof data.detail === 'string' && data.detail.trim()) {
      return data.detail
    }
    // FastAPI validation errors arrive as [{ loc, msg, type }]
    if (Array.isArray(data.detail)) {
      const described = data.detail.find(
        (item): item is { msg: string } =>
          typeof item === 'object' && item !== null && typeof (item as { msg?: unknown }).msg === 'string',
      )
      if (described) {
        return described.msg
      }
    }
  }
  return translate(fallbackKey)
}

let refreshPromise: Promise<string> | null = null
let lastAuthFailureTimestamp = 0
let isRedirectingToLogin = false

// Create axios instance
const request: AxiosInstance = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || '/api/v1',
  timeout: 30000,
  headers: {
    'Content-Type': 'application/json',
  },
})

function normalizeStoredToken(value: string | null): string {
  if (!value || value === 'undefined' || value === 'null') {
    return ''
  }
  return value
}

function isAuthExcluded(url?: string): boolean {
  return AUTH_EXCLUDED_PATHS.some((path) => url?.includes(path))
}

function decodeBase64Url(value: string): string {
  const normalizedValue = value.replace(/-/g, '+').replace(/_/g, '/')
  const padding = normalizedValue.length % 4
  const paddedValue = padding ? normalizedValue.padEnd(normalizedValue.length + (4 - padding), '=') : normalizedValue
  return atob(paddedValue)
}

function shouldRefreshAccessToken(token: string): boolean {
  try {
    const payload = JSON.parse(decodeBase64Url(token.split('.')[1] || '')) as { exp?: number }
    if (!payload.exp) {
      return false
    }
    const now = Math.floor(Date.now() / 1000)
    return payload.exp - now <= 60
  } catch {
    return false
  }
}

async function redirectToLogin() {
  // Prevent multiple simultaneous redirects
  if (isRedirectingToLogin) {
    return
  }

  const authStore = useAuthStore()
  authStore.clearAuth()

  const now = Date.now()
  // Show message only if it's been more than 5 seconds since last auth failure
  if (now - lastAuthFailureTimestamp > 5000) {
    ElMessage.closeAll()
    ElMessage.warning({
      message: translate('errors.session_expired'),
      duration: 3000,
      showClose: true,
    })
    lastAuthFailureTimestamp = now
  }

  // Mark as redirecting to prevent duplicate calls
  isRedirectingToLogin = true

  if (router.currentRoute.value.path !== '/login') {
    await router.replace('/login')
  }

  // Reset flag after navigation
  setTimeout(() => {
    isRedirectingToLogin = false
  }, 1000)
}

async function refreshAccessToken(): Promise<string> {
  if (!refreshPromise) {
    const authStore = useAuthStore()
    refreshPromise = authStore.refreshSession().finally(() => {
      refreshPromise = null
    })
  }

  return refreshPromise
}

// Request interceptor - add JWT token
request.interceptors.request.use(
  async (config) => {
    const tracked = config as RetryableRequestConfig

    config.headers['Accept-Language'] = currentLocale()

    if (config.url?.includes('/auth/')) {
      config.timeout = Math.min(config.timeout ?? 30000, AUTH_TIMEOUT_MS)
    }

    // Announce the request, unless it is background traffic. The id travels with
    // the config so that whichever interceptor sees the request settle closes it.
    if (!tracked._silent && !isSilentRequest(config.url)) {
      tracked._progressId = beginProgress()
    }

    // The device record travels with every request — including the login that
    // creates the session — so the server can describe a session's device
    // accurately instead of guessing from the user agent string.
    try {
      config.headers[CLIENT_DEVICE_HEADER] = await getClientDeviceHeader()
    } catch {
      // Display metadata only: the request still carries its user agent.
    }

    if (isAuthExcluded(config.url)) {
      return config
    }

    let token = normalizeStoredToken(localStorage.getItem('access_token'))
    const refreshToken = normalizeStoredToken(localStorage.getItem('refresh_token'))

    if (token && refreshToken && shouldRefreshAccessToken(token)) {
      try {
        token = await refreshAccessToken()
      } catch (error) {
        endProgress(tracked._progressId)
        // A browser that blocks the TLS handshake gives no HTTP answer. That is
        // not an expired session: keep the stored tokens and let the reachability
        // probe show certificate guidance so a reload can recover the session.
        if (isNetworkFailure(error)) {
          void confirmBackendDown()
        } else {
          await redirectToLogin()
        }
        return Promise.reject(error)
      }
    }

    if (token) {
      config.headers.Authorization = `Bearer ${token}`
    }
    return config
  },
  (error) => {
    return Promise.reject(error)
  }
)

// Response interceptor - handle errors
request.interceptors.response.use(
  (response: AxiosResponse) => {
    const config = response.config as RetryableRequestConfig
    endProgress(config._progressId)
    // An answer is the one thing a probe cannot argue with: whatever was said about
    // the service being gone, it is not gone. This is also what ends an outage
    // without the reader pressing anything.
    markBackendAvailable()
    return response.data
  },
  async (error: AxiosError) => {
    const { response } = error
    const originalRequest = error.config as RetryableRequestConfig | undefined
    // close the progress slot whatever the outcome - the retry below opens its own
    endProgress(originalRequest?._progressId)
    const responseData = response?.data as ErrorPayload | undefined

    if (response) {
      switch (response.status) {
        case 401:
          // Don't show additional error message - redirectToLogin handles it
          if (originalRequest && !originalRequest._retry && !isAuthExcluded(originalRequest.url)) {
            originalRequest._retry = true
            try {
              const token = await refreshAccessToken()
              originalRequest.headers.Authorization = `Bearer ${token}`
              return request(originalRequest)
            } catch (refreshError) {
              if (isNetworkFailure(refreshError)) {
                void confirmBackendDown()
              } else {
                await redirectToLogin()
              }
            }
          } else if (!isAuthExcluded(originalRequest?.url)) {
            await redirectToLogin()
          }
          break

        case 403:
          // Only show error if not handled by the calling component
          if (!originalRequest?.url?.includes('/auth/')) {
            ElMessage.error(backendMessage(responseData, 'errors.permission_denied'))
          }
          break

        case 404:
          // Only show error if not handled by the calling component
          if (!originalRequest?._suppressGlobalError && !originalRequest?.url?.includes('/auth/')) {
            ElMessage.error(backendMessage(responseData, 'errors.resource_not_found'))
          }
          break

        case 400:
        case 409:
        case 422:
          // For validation errors on auth endpoints, let the view handle it
          // Don't show duplicate messages
          if (!originalRequest?._suppressGlobalError && !originalRequest?.url?.includes('/auth/')) {
            ElMessage.error(backendMessage(responseData, 'errors.validation_error'))
          }
          break

        case 500:
          // A 500 can be a real server error or - behind a dev proxy - a backend
          // that is gone. The health probe tells them apart before any page shows.
          void confirmBackendDown()
          if (
            !originalRequest?._suppressGlobalError &&
            !isSilentRequest(originalRequest?.url) &&
            !originalRequest?.url?.includes('/auth/')
          ) {
            ElMessage.error(translate('errors.server_error'))
          }
          break

        case 502:
        case 503:
        case 504:
          // The gateway answered for a backend that is not there: confirm against
          // the health endpoint (which fails the same way) before showing the page.
          void confirmBackendDown()
          if (
            !originalRequest?._suppressGlobalError &&
            !isSilentRequest(originalRequest?.url) &&
            !originalRequest?.url?.includes('/auth/')
          ) {
            ElMessage.error(translate('errors.service_temporarily_unavailable'))
          }
          break

        default:
          // For other errors, only show if not an auth endpoint
          if (!originalRequest?._suppressGlobalError && !originalRequest?.url?.includes('/auth/')) {
            ElMessage.error(backendMessage(responseData, 'errors.generic'))
          }
      }
    } else {
      // Network-level failure: the server could not be reached at all. That can be
      // the service down, or just the reader's connection - the health probe tells
      // them apart before any page shows. Background traffic is included: a
      // heartbeat is how an idle reader notices the service went away, and the
      // probe keeps one flaky poll from putting the page up.
      void confirmBackendDown()
      // Auth views render their own connection guidance; a toast on top of it
      // would say "Network error" when the real cause is a blocked certificate.
      if (
        !originalRequest?._suppressGlobalError &&
        !isSilentRequest(originalRequest?.url) &&
        !isAuthExcluded(originalRequest?.url)
      ) {
        ElMessage.error(translate('errors.network_error'))
      }
    }

    return Promise.reject(error)
  }
)

export default request
