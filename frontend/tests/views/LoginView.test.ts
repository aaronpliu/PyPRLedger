import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import ElementPlus from 'element-plus'
import { createI18n } from 'vue-i18n'
import { createMemoryHistory, createRouter } from 'vue-router'
import LoginView from '@/views/auth/LoginView.vue'
import enMessages from '@/locales/en.json'

const { login, confirmBackendDown } = vi.hoisted(() => ({
  login: vi.fn(),
  confirmBackendDown: vi.fn(),
}))

vi.mock('@/stores/auth', () => ({
  useAuthStore: () => ({ login }),
}))
vi.mock('@/api/rbac', () => ({
  rbacApi: { getRegistrationEnabled: vi.fn().mockResolvedValue({ registration_enabled: false }) },
}))
vi.mock('@/composables/useBackendAvailability', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@/composables/useBackendAvailability')>()
  return { ...actual, confirmBackendDown }
})

async function mountLogin() {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', component: { template: '<div />' } },
      { path: '/login', component: LoginView },
    ],
  })
  await router.push('/login')
  await router.isReady()

  const i18n = createI18n({ legacy: false, locale: 'en', messages: { en: enMessages } })
  const wrapper = mount(LoginView, {
    global: {
      plugins: [ElementPlus, i18n, router],
      stubs: {
        AuthSplitLayout: { template: '<div><slot /></div>' },
        BrandLogo: true,
      },
    },
  })
  await flushPromises()
  return wrapper
}

async function submitLogin(wrapper: Awaited<ReturnType<typeof mountLogin>>) {
  await wrapper.find('#login-username').setValue('tester')
  await wrapper.find('#login-password').setValue('secret')
  await wrapper.find('form').trigger('submit')
  await flushPromises()
}

describe('LoginView connection failure handling', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    vi.spyOn(console, 'error').mockImplementation(() => {})
  })

  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('shows certificate guidance and reload instead of a login failure when the browser blocks the connection', async () => {
    const reload = vi.spyOn(window.location, 'reload').mockImplementation(() => {})
    login.mockRejectedValue(Object.assign(new Error('Network Error'), { isAxiosError: true, code: 'ERR_NETWORK' }))

    const wrapper = await mountLogin()
    await submitLogin(wrapper)

    expect(confirmBackendDown).toHaveBeenCalled()
    expect(wrapper.text()).toContain(enMessages.errors.connection_blocked)
    expect(wrapper.text()).toContain(enMessages.errors.connection_blocked_hint)
    expect(wrapper.text()).toContain(enMessages.errors.reload_page)
    expect(wrapper.text()).not.toContain('Network Error')
    expect(wrapper.text()).not.toContain(enMessages.auth.login_failed)

    const reloadButton = wrapper.findAll('button').find((button) => button.text() === enMessages.errors.reload_page)
    expect(reloadButton).toBeDefined()
    await reloadButton!.trigger('click')
    expect(reload).toHaveBeenCalled()
  })

  it('still shows the backend message for a real login rejection', async () => {
    login.mockRejectedValue({
      isAxiosError: true,
      response: { status: 401, data: { message: 'Invalid credentials' } },
    })

    const wrapper = await mountLogin()
    await submitLogin(wrapper)

    expect(confirmBackendDown).not.toHaveBeenCalled()
    expect(wrapper.text()).toContain('Invalid credentials')
    expect(wrapper.text()).not.toContain(enMessages.errors.connection_blocked)
  })
})
