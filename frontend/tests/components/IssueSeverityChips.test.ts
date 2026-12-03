import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import ElementPlus from 'element-plus'
import { createI18n } from 'vue-i18n'
import IssueSeverityChips from '@/components/review/IssueSeverityChips.vue'
import type { AIReviewIssue } from '@/api/reviews'
import enMessages from '@/locales/en.json'

/* eslint-disable @typescript-eslint/no-explicit-any */
type AnyWrapper = any

function issue(patch: Partial<AIReviewIssue>): AIReviewIssue {
  return {
    category: 'bug',
    severity: 'low',
    file: 'a.ts',
    description: 'something to fix',
    ...patch,
  }
}

function mountChips(issues?: AIReviewIssue[] | null) {
  const i18n = createI18n({ legacy: false, locale: 'en', messages: { en: enMessages } })
  return mount(IssueSeverityChips, {
    props: { issues },
    global: {
      plugins: [ElementPlus, i18n],
      // The tooltip body is teleported and only painted on hover, so render its
      // slot inline: the test is about what the popup says, not when it opens.
      stubs: {
        'el-tooltip': {
          template: '<div class="tooltip-stub"><slot name="content" /><slot /></div>',
        },
      },
    },
  })
}

describe('IssueSeverityChips', () => {
  it('says there are no issues when the review found none', () => {
    const withNone = mountChips([])
    expect(withNone.find('.severity-chips').exists()).toBe(false)
    expect(withNone.find('.severity-empty').text()).toBe('No issues')

    const withoutData = mountChips(null)
    expect(withoutData.find('.severity-empty').text()).toBe('No issues')
  })

  it('shows one circle per reported level, worst first, carrying its count', () => {
    const wrapper = mountChips([
      issue({ severity: 'low' }),
      issue({ severity: 'critical' }),
      issue({ severity: 'critical' }),
      issue({ severity: 'high' }),
    ])

    const chips = wrapper.findAll('.severity-chip')
    expect(chips.map((chip: AnyWrapper) => chip.text())).toEqual(['C2', 'H1', 'L1'])
    expect(chips[0].classes()).toContain('severity-chip-critical')
    expect(chips[1].classes()).toContain('severity-chip-high')
    expect(chips[2].classes()).toContain('severity-chip-low')
    expect(wrapper.find('.severity-empty').exists()).toBe(false)
  })

  it('names the level and lists at most three of its issues on hover', () => {
    const wrapper = mountChips([
      issue({ severity: 'high', file: 'a.ts', description: 'first problem' }),
      issue({ severity: 'high', file: 'b.ts', description: 'second problem' }),
      issue({ severity: 'high', file: 'c.ts', description: 'third problem' }),
      issue({ severity: 'high', file: 'd.ts', description: 'fourth problem' }),
    ])

    const tooltip = wrapper.find('.tooltip-stub')
    expect(tooltip.text()).toContain('High (4)')
    expect(tooltip.text()).toContain('a.ts')
    expect(tooltip.text()).toContain('third problem')
    expect(tooltip.text()).not.toContain('fourth problem')
    expect(tooltip.text()).toContain('…and 1 more')
  })
})
