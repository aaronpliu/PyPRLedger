export const PASSWORD_MIN_LENGTH = 8

export type PasswordRule = 'min_length' | 'uppercase' | 'lowercase' | 'number' | 'special'

export interface PasswordRuleStatus {
  rule: PasswordRule
  met: boolean
}

export const PASSWORD_RULES: PasswordRule[] = [
  'min_length',
  'uppercase',
  'lowercase',
  'number',
  'special',
]

export function checkPasswordRules(password: string): Record<PasswordRule, boolean> {
  return {
    min_length: password.length >= PASSWORD_MIN_LENGTH,
    uppercase: /[A-Z]/.test(password),
    lowercase: /[a-z]/.test(password),
    number: /[0-9]/.test(password),
    special: /[^A-Za-z0-9\s]/.test(password),
  }
}

export function passwordRuleStatuses(password: string): PasswordRuleStatus[] {
  const checks = checkPasswordRules(password)
  return PASSWORD_RULES.map((rule) => ({ rule, met: checks[rule] }))
}

export function isPasswordValid(password: string): boolean {
  return PASSWORD_RULES.every((rule) => checkPasswordRules(password)[rule])
}

export function firstUnmetPasswordRule(password: string): PasswordRule | null {
  const checks = checkPasswordRules(password)
  return PASSWORD_RULES.find((rule) => !checks[rule]) ?? null
}
