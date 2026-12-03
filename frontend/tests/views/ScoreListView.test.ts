import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import ElementPlus from 'element-plus'
import { createI18n } from 'vue-i18n'
import enMessages from '@/locales/en.json'

const api = vi.hoisted(() => ({
  getStats: vi.fn(),
  listScores: vi.fn(),
  listProjects: vi.fn(),
  listApps: vi.fn(),
  push: vi.fn(),
}))

vi.mock('@/api/scores', () => ({
  scoresApi: {
    getStats: api.getStats,
    listScores: api.listScores,
  },
}))

vi.mock('@/api/projects', () => ({
  projectsApi: {
    listProjects: api.listProjects,
  },
}))

vi.mock('@/api/projectRegistry', () => ({
  projectRegistryApi: {
    listApps: api.listApps,
  },
}))

vi.mock('vue-router', () => ({ useRouter: () => ({ push: api.push }) }))

// The delete action asks the store for the current user; the real store pulls in
// the router, which this file stubs out entirely
vi.mock('@/stores/auth', () => ({
  useAuthStore: () => ({ currentUser: { username: 'alice' } }),
}))

const mountedWrappers: any[] = []

async function mountView() {
  const { default: ScoreListView } = await import('@/views/scores/ScoreListView.vue')
  const i18n = createI18n({ legacy: false, locale: 'en', messages: { en: enMessages } })
  const wrapper = mount(ScoreListView, {
    global: { plugins: [ElementPlus, i18n] },
  })
  mountedWrappers.push(wrapper)
  await flushPromises()
  return wrapper
}

function scoreRow(overrides: Record<string, unknown> = {}) {
  return {
    id: 1,
    reviewer: 'alice',
    score: 7,
    pull_request_id: '1234',
    project_key: 'PROJ',
    repository_slug: 'my-repo',
    created_date: '2026-12-01T10:00:00Z',
    ...overrides,
  }
}

async function mountWithBranches(source: string | null, target: string | null) {
  api.listScores.mockResolvedValue({
    items: [scoreRow({ source_branch: source, target_branch: target })],
    total: 1,
  })
  return mountView()
}

/** How many times `needle` appears in `haystack`. */
function occurrences(haystack: string, needle: string) {
  return haystack.split(needle).length - 1
}

beforeEach(() => {
  api.getStats.mockResolvedValue({ average_score: 7, total_reviews: 1, total_scores: 1 })
  api.listScores.mockResolvedValue({ items: [], total: 0 })
  api.listProjects.mockResolvedValue({ items: [], total: 0 })
  api.listApps.mockResolvedValue([])
})

afterEach(() => {
  while (mountedWrappers.length) mountedWrappers.pop()?.unmount()
  vi.clearAllMocks()
})

describe('ScoreListView — branch column', () => {
  it('prints a long branch pair on one line, not twice', async () => {
    const wrapper = await mountWithBranches(
      'master',
      'feature/new-dashboard-redesign-for-the-reporting-page',
    )
    const cell = wrapper.find('.branch-info')

    // The regression: a second line repeated the same pair under the first
    expect(wrapper.findAll('.branch-line')).toHaveLength(1)
    expect(cell.findAll('.source-branch')).toHaveLength(1)
    expect(cell.findAll('.target-branch')).toHaveLength(1)

    const text = cell.text()
    expect(occurrences(text, 'master')).toBe(1)
    expect(occurrences(text, 'feature/new-dashboard-redesign-for-the-reporting-page')).toBe(1)
  })

  it('prints a short branch pair once each', async () => {
    const wrapper = await mountWithBranches('master', 'main')
    const cell = wrapper.find('.branch-info')

    // the spacing between the two names is the flex gap, not part of their text
    expect(cell.find('.source-branch').text()).toBe('master')
    expect(cell.find('.branch-arrow').text()).toBe('→')
    expect(cell.find('.target-branch').text()).toBe('main')
    expect(cell.findAll('.source-branch')).toHaveLength(1)
  })

  it('keeps the whole branch name in the title, so the ellipse loses nothing', async () => {
    const source = 'release/2026-12'
    const target = 'feature/PRL-4812-rework-the-score-list'
    const wrapper = await mountWithBranches(source, target)
    const cell = wrapper.find('.branch-info')

    expect(cell.find('.source-branch').attributes('title')).toBe(source)
    expect(cell.find('.target-branch').attributes('title')).toBe(target)
    // the DOM keeps the full text; the column is what shortens it
    expect(cell.find('.source-branch').text()).toBe(source)
    expect(cell.find('.target-branch').text()).toBe(target)
  })

  it('shows N/A for a branch the review does not carry', async () => {
    const wrapper = await mountWithBranches(null, null)
    const cell = wrapper.find('.branch-info')

    expect(cell.find('.source-branch').text()).toBe('N/A')
    expect(cell.find('.target-branch').text()).toBe('N/A')
    // no tooltip for a value that is not there
    expect(cell.find('.source-branch').attributes('title')).toBeUndefined()
  })

  it('shows one branch even when only the target is known', async () => {
    const wrapper = await mountWithBranches(null, 'main')
    const cell = wrapper.find('.branch-info')

    expect(cell.find('.source-branch').text()).toBe('N/A')
    expect(cell.find('.target-branch').text()).toBe('main')
    expect(cell.findAll('.branch-line')).toHaveLength(1)
  })
})
