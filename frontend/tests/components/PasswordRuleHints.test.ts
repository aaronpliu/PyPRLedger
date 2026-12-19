import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import ElementPlus from 'element-plus'
import { createI18n } from 'vue-i18n'
import PasswordRuleHints from '@/components/auth/PasswordRuleHints.vue'
import enMessages from '@/locales/en.json'

function mountHints(password: string) {
  const i18n = createI18n({
    legacy: false,
    locale: 'en',
    messages: { en: enMessages },
  })
  return mount(PasswordRuleHints, {
    props: { password },
    global: { plugins: [ElementPlus, i18n] },
  })
}

describe('PasswordRuleHints', () => {
  it('lights each rule up as it matches without marking unmet rules red', async () => {
    const wrapper = mountHints('')

    expect(wrapper.findAll('.password-rule-hint.is-met')).toHaveLength(0)
    expect(wrapper.findAll('.password-rule-hint.is-unmet')).toHaveLength(5)
    expect(wrapper.findAll('.password-rule-hint.is-error')).toHaveLength(0)

    await wrapper.setProps({ password: 'Ab1!' })
    expect(wrapper.findAll('.password-rule-hint.is-met')).toHaveLength(4)
    expect(wrapper.findAll('.password-rule-hint.is-unmet')).toHaveLength(1)
    expect(wrapper.findAll('.password-rule-hint.is-error')).toHaveLength(0)

    await wrapper.setProps({ password: 'StrongPass1!' })
    expect(wrapper.findAll('.password-rule-hint.is-met')).toHaveLength(5)
    expect(wrapper.findAll('.password-rule-hint.is-unmet')).toHaveLength(0)
  })
})
