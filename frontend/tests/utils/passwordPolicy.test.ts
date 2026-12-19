import { describe, expect, it } from 'vitest'
import {
  checkPasswordRules,
  firstUnmetPasswordRule,
  isPasswordValid,
  passwordRuleStatuses,
} from '@/utils/passwordPolicy'

describe('passwordPolicy', () => {
  it('requires every rule for a compliant password', () => {
    expect(checkPasswordRules('StrongPass1!')).toEqual({
      min_length: true,
      uppercase: true,
      lowercase: true,
      number: true,
      special: true,
    })
    expect(isPasswordValid('StrongPass1!')).toBe(true)
    expect(firstUnmetPasswordRule('StrongPass1!')).toBeNull()
  })

  it('reports each unmet rule independently', () => {
    expect(checkPasswordRules('Aa1!aaa')).toEqual({
      min_length: false,
      uppercase: true,
      lowercase: true,
      number: true,
      special: true,
    })
    expect(checkPasswordRules('aaaaaaaa1!')).toMatchObject({ uppercase: false })
    expect(checkPasswordRules('AAAAAAAA1!')).toMatchObject({ lowercase: false })
    expect(checkPasswordRules('Aaaaaaa!')).toMatchObject({ number: false })
    expect(checkPasswordRules('Aaaaaaa1')).toMatchObject({ special: false })
    expect(checkPasswordRules('Aaaaaaa 1')).toMatchObject({ special: false })
  })

  it('exposes rule statuses in display order', () => {
    expect(passwordRuleStatuses('Ab1!')).toEqual([
      { rule: 'min_length', met: false },
      { rule: 'uppercase', met: true },
      { rule: 'lowercase', met: true },
      { rule: 'number', met: true },
      { rule: 'special', met: true },
    ])
  })

  it('returns the first missing rule', () => {
    expect(firstUnmetPasswordRule('')).toBe('min_length')
    expect(firstUnmetPasswordRule('aaaaaaaa')).toBe('uppercase')
    expect(firstUnmetPasswordRule('AAAAAAAA')).toBe('lowercase')
    expect(firstUnmetPasswordRule('Aaaaaaaa')).toBe('number')
    expect(firstUnmetPasswordRule('Aaaaaaa1')).toBe('special')
  })
})
