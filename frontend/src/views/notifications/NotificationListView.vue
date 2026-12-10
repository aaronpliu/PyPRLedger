<template>
  <div class="notification-page">
    <!-- Page header -->
    <div class="page-header">
      <div class="header-title-group">
        <h2>{{ t('notifications.title') }}</h2>
        <el-tooltip :content="t('notifications.visibility_tooltip')" placement="right">
          <el-icon><QuestionFilled /></el-icon>
        </el-tooltip>
      </div>
      <div class="header-actions">
        <el-button type="primary" @click="markAllAsRead" :disabled="!hasUnread">
          {{ t('notifications.mark_all_read') }}
        </el-button>
        <el-button :aria-label="t('common.refresh')" :title="t('common.refresh')" @click="loadNotifications">
          <el-icon><Refresh /></el-icon>
        </el-button>
      </div>
    </div>

    <!-- Filters only: the counts live in the column headers, so there is one
         place to read "how many" instead of a summary row repeating them -->
    <div class="toolbar">
      <div class="filters">
        <el-select v-model="filters.type" clearable :placeholder="t('notifications.filter_type')" style="width: 170px">
          <el-option :label="t('notifications.all_types')" value="" />
          <el-option :label="t('notifications.type_review_assigned')" value="review_assigned" />
          <el-option :label="t('notifications.type_review_completed')" value="review_completed" />
          <el-option :label="t('notifications.type_delegation_expiry')" value="delegation_expiry" />
          <el-option :label="t('notifications.type_pat_expiry')" value="pat_expiry" />
          <el-option :label="t('notifications.type_system_alert')" value="system_alert" />
        </el-select>

        <el-select v-model="filters.priority" clearable :placeholder="t('notifications.filter_priority')" style="width: 130px">
          <el-option :label="t('notifications.all_priorities')" value="" />
          <el-option :label="t('notifications.priority_urgent')" value="urgent" />
          <el-option :label="t('notifications.priority_high')" value="high" />
          <el-option :label="t('notifications.priority_normal')" value="normal" />
          <el-option :label="t('notifications.priority_low')" value="low" />
        </el-select>

        <el-select v-model="filters.is_read" clearable :placeholder="t('notifications.filter_status')" style="width: 130px">
          <el-option :label="t('notifications.status_unread')" :value="false" />
          <el-option :label="t('notifications.status_read')" :value="true" />
        </el-select>

        <el-button type="primary" @click="applyFilters">{{ t('common.apply') }}</el-button>
        <el-button @click="resetFilters">{{ t('common.reset') }}</el-button>
      </div>
    </div>

    <!-- Priority board: one column per level, most severe first. The board
         itself fills the page; only the columns scroll, so urgent items stay
         on screen no matter how deep the backlog runs. -->
    <div class="board" v-loading="loading">
      <el-empty
        v-if="!loading && notifications.length === 0"
        :description="t('notifications.empty_state')"
        class="board-empty"
      />

      <section
        v-for="col in columns"
        :key="col.key"
        class="board-column"
        :class="`column-${col.key}`"
      >
        <header class="column-header">
          <span class="column-dot" aria-hidden="true"></span>
          <span class="column-title">{{ col.label }}</span>
          <span class="column-count">{{ col.total }}</span>
          <span class="column-unread" v-if="col.unread > 0">{{ col.unread }}</span>
        </header>

        <div class="column-body">
          <div v-if="col.rows.length === 0" class="column-empty">
            {{ t('notifications.column_empty') }}
          </div>

          <template v-for="row in col.rows" :key="row.key">
            <!-- Read cards fold away under this divider: the columns are a
                 to-do board, so an acknowledged card leaves the unread queue
                 instead of sitting in it at reduced opacity -->
            <button
              v-if="row.kind === 'read-divider'"
              type="button"
              class="read-divider"
              :aria-expanded="isReadGroupOpen(col.key)"
              @click="toggleReadGroup(col.key)"
            >
              <el-icon
                class="read-divider-chevron"
                :class="{ 'is-open': isReadGroupOpen(col.key) }"
                aria-hidden="true"
              >
                <ArrowRight />
              </el-icon>
              <span>{{ t('notifications.read_group') }}</span>
              <span class="read-divider-count">{{ row.count }}</span>
            </button>

            <article
              v-else
              class="notif-card"
              :class="{ 'is-read': row.notif.is_read }"
              @click="handleNotificationClick(row.notif)"
            >
              <div class="card-top">
                <span class="unread-dot" v-if="!row.notif.is_read" aria-hidden="true"></span>
                <span class="card-type">{{ getTypeLabel(row.notif.type) }}</span>
                <span class="card-time">{{ formatTime(row.notif.created_at) }}</span>
              </div>

              <h4 class="card-title">{{ row.notif.title }}</h4>
              <p class="card-message">{{ row.notif.message }}</p>

              <div class="card-actions">
                <!-- A real link is what a keyboard can follow; the card itself
                     stays clickable for the mouse, but is not the only way in -->
                <router-link
                  v-if="cardTarget(row.notif)"
                  :to="cardTarget(row.notif)!"
                  class="card-link"
                  @click.stop="markReadOnOpen(row.notif)"
                >
                  {{ t('notifications.view_related', { target: getRelatedTypeLabel(row.notif.related_type) }) }}
                </router-link>
                <span class="card-actions-spacer"></span>
                <el-button
                  v-if="!row.notif.is_read"
                  size="small"
                  type="primary"
                  link
                  @click.stop="markAsRead(row.notif.id)"
                >
                  {{ t('notifications.mark_read') }}
                </el-button>
                <el-tooltip :content="t('common.delete')" placement="top">
                  <el-button
                    size="small"
                    type="danger"
                    link
                    :aria-label="t('common.delete')"
                    @click.stop="deleteNotification(row.notif.id)"
                  >
                    <el-icon><Delete /></el-icon>
                  </el-button>
                </el-tooltip>
              </div>
            </article>
          </template>
        </div>
      </section>
    </div>

    <!-- A window, not a page: the board is one queue per priority, so paging it
         would cut a column in half and claim the rest does not exist -->
    <div class="board-footer" v-if="total > notifications.length">
      <span class="board-footer-count">
        {{ t('notifications.showing', { loaded: notifications.length, total }) }}
      </span>
      <el-button size="small" :loading="loading" @click="loadMore">
        {{ t('notifications.load_more') }}
      </el-button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Refresh, QuestionFilled, Delete, ArrowRight } from '@element-plus/icons-vue'
import { notificationsApi, type Notification } from '@/api/notifications'

const router = useRouter()
const { t, locale } = useI18n()

const loading = ref(false)
const notifications = ref<Notification[]>([])
const total = ref(0)

// The board is loaded as one window and grown on demand. Paging it by item
// count would slice a priority column in half and let the board claim that the
// urgent queue is empty while urgent cards sit on another page.
//
// The window grows by asking for one more server page, not by asking for a
// bigger page: the list endpoint caps page_size at 100, so a growing page_size
// made "Load more" answer 422 as soon as it passed the first window.
const PAGE_SIZE = 100
const loadedPages = ref(1)

const hasUnread = computed(() => notifications.value.some((n) => !n.is_read))

const filters = ref({
  type: '',
  priority: '',
  is_read: undefined as boolean | undefined,
})

// The board reads left to right by severity; a priority filter simply empties
// the columns it excludes rather than changing the layout
const PRIORITY_ORDER = ['urgent', 'high', 'normal', 'low'] as const

// A column lists what still needs doing first; acknowledged cards fold away
// beneath them, one fold per column, closed until asked for
const expandedRead = ref<Set<string>>(new Set())

type ColumnRow =
  | { kind: 'notif'; key: string; notif: Notification }
  | { kind: 'read-divider'; key: string; count: number }

function isReadGroupOpen(priority: string): boolean {
  // Filtering the page to read notifications would otherwise land on a board
  // that looks empty, so that filter opens the fold it is asking about
  return filters.value.is_read === true || expandedRead.value.has(priority)
}

function toggleReadGroup(priority: string) {
  const next = new Set(expandedRead.value)
  if (next.has(priority)) next.delete(priority)
  else next.add(priority)
  expandedRead.value = next
}

const columns = computed(() =>
  PRIORITY_ORDER.map((priority) => {
    const items = notifications.value.filter((n) => n.priority === priority)
    const unread = items.filter((n) => !n.is_read)
    const read = items.filter((n) => n.is_read)

    const rows: ColumnRow[] = unread.map((notif) => ({
      kind: 'notif',
      key: `notif-${notif.id}`,
      notif,
    }))

    if (read.length > 0) {
      rows.push({ kind: 'read-divider', key: `read-${priority}`, count: read.length })
      if (isReadGroupOpen(priority)) {
        rows.push(
          ...read.map((notif) => ({ kind: 'notif' as const, key: `notif-${notif.id}`, notif })),
        )
      }
    }

    return {
      key: priority,
      label: getPriorityLabel(priority),
      unread: unread.length,
      total: items.length,
      rows,
    }
  }),
)

onMounted(() => {
  loadNotifications()
})

async function fetchWindow(pageCount: number) {
  const items: Notification[] = []
  let available = 0

  for (let page = 1; page <= pageCount; page += 1) {
    const response = await notificationsApi.getNotifications({
      page,
      page_size: PAGE_SIZE,
      notification_type: filters.value.type || undefined,
      priority: filters.value.priority || undefined,
      is_read: filters.value.is_read,
    })
    items.push(...response.items)
    available = response.total
    if (response.items.length < PAGE_SIZE) break
  }

  return { items, total: available }
}

async function loadNotifications() {
  loading.value = true
  try {
    const { items, total: count } = await fetchWindow(loadedPages.value)
    notifications.value = items
    total.value = count
  } catch (error) {
    ElMessage.error(t('notifications.load_error'))
    console.error('Failed to load notifications:', error)
  } finally {
    loading.value = false
  }
}

function loadMore() {
  loadedPages.value += 1
  loadNotifications()
}

async function applyFilters() {
  loadedPages.value = 1
  await loadNotifications()
}

function resetFilters() {
  filters.value = {
    type: '',
    priority: '',
    is_read: undefined,
  }
  loadedPages.value = 1
  loadNotifications()
}

async function markAsRead(id: number) {
  try {
    await notificationsApi.markAsRead(id)
    ElMessage.success(t('notifications.marked_read'))
    await loadNotifications()
  } catch (error) {
    ElMessage.error(t('notifications.mark_read_error'))
    console.error('Failed to mark as read:', error)
  }
}

async function markAllAsRead() {
  try {
    await ElMessageBox.confirm(
      t('notifications.confirm_mark_all'),
      t('common.confirm'),
      {
        confirmButtonText: t('common.confirm'),
        cancelButtonText: t('common.cancel'),
        type: 'warning',
      }
    )

    await notificationsApi.markAllAsRead()
    ElMessage.success(t('notifications.all_marked_read'))
    await loadNotifications()
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error(t('notifications.mark_all_error'))
      console.error('Failed to mark all as read:', error)
    }
  }
}

async function deleteNotification(id: number) {
  try {
    await ElMessageBox.confirm(
      t('notifications.confirm_delete'),
      t('common.confirm'),
      {
        confirmButtonText: t('common.confirm'),
        cancelButtonText: t('common.cancel'),
        type: 'warning',
      }
    )

    await notificationsApi.deleteNotification(id)
    ElMessage.success(t('notifications.deleted'))
    await loadNotifications()
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error(t('notifications.delete_error'))
      console.error('Failed to delete notification:', error)
    }
  }
}

function handleNotificationClick(notif: Notification) {
  if (!notif.is_read) {
    markAsRead(notif.id)
  }
  if (notif.related_id) {
    navigateToRelated(notif)
  }
}

// The card's own click covers the mouse; the link below is the keyboard path
// and marks the notification read as it opens, exactly like the card does
function markReadOnOpen(notif: Notification) {
  if (!notif.is_read) {
    markAsRead(notif.id)
  }
}

function cardTarget(notif: Notification): string | null {
  if (!notif.related_id || !notif.related_type) return null

  switch (notif.related_type) {
    case 'pull_request':
      // The reviews list filtered by PR ID with from_notification, so archived
      // or scored reviews stay visible
      return `/reviews?pr_id=${notif.related_id}&from_notification=true`
    case 'project':
      return `/projects/${notif.related_id}`
    case 'delegation':
      // Delegation notices point at the delegation board, where access can be
      // extended or revoked
      return '/delegations'
    default:
      return null
  }
}

function navigateToRelated(notif: Notification) {
  const target = cardTarget(notif)
  if (!target) {
    ElMessage.info(t('notifications.no_related_link'))
    return
  }
  router.push(target)
}

function getPriorityLabel(priority: string): string {
  const labels: Record<string, string> = {
    urgent: t('notifications.priority_urgent'),
    high: t('notifications.priority_high'),
    normal: t('notifications.priority_normal'),
    low: t('notifications.priority_low'),
  }
  return labels[priority] || priority
}

function getTypeLabel(type: string): string {
  const labels: Record<string, string> = {
    review_assigned: t('notifications.type_review_assigned'),
    review_completed: t('notifications.type_review_completed'),
    delegation_expiry: t('notifications.type_delegation_expiry'),
    pat_expiry: t('notifications.type_pat_expiry'),
    system_alert: t('notifications.type_system_alert'),
  }
  return labels[type] || type
}

function getRelatedTypeLabel(type?: string): string {
  if (!type) return ''
  const labels: Record<string, string> = {
    pull_request: 'PR',
    project: 'Project',
  }
  return labels[type] || type
}

function formatTime(dateString: string): string {
  const date = new Date(dateString)
  const now = new Date()
  const diffMs = now.getTime() - date.getTime()
  const diffMins = Math.floor(diffMs / 60000)
  const diffHours = Math.floor(diffMs / 3600000)
  const diffDays = Math.floor(diffMs / 86400000)

  if (diffMins < 1) return t('time.just_now')
  if (diffMins < 60) return `${diffMins} ${t('time.minutes_ago')}`
  if (diffHours < 24) return `${diffHours} ${t('time.hours_ago')}`
  if (diffDays < 7) return `${diffDays} ${t('time.days_ago')}`

  // Bound to the interface language rather than the browser's, so a Chinese
  // session does not print American dates
  return date.toLocaleDateString(locale.value)
}
</script>

<style scoped>
/* The page is a flex column that fills the layout's main area: the board
   stretches to whatever the window gives it and only its columns scroll */
.notification-page {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

/* ---- Page header ---- */
.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
}

.header-title-group {
  display: flex;
  align-items: center;
  gap: 8px;
}

.header-title-group h2 {
  margin: 0;
  font-size: 20px;
}

.header-title-group .el-icon {
  color: var(--el-text-color-secondary);
  cursor: help;
}

.header-actions {
  display: flex;
  gap: 8px;
}

/* ---- Toolbar: filters sit on their own row; counts belong to the columns ---- */
.toolbar {
  display: flex;
  justify-content: flex-end;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.filters {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

/* ---- Board ---- */
.board {
  flex: 1;
  min-height: 0;
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
  align-items: stretch;
}

.board-empty {
  grid-column: 1 / -1;
}

.board-column {
  display: flex;
  flex-direction: column;
  min-height: 0;
  background: var(--el-fill-color-lighter);
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 12px;
  overflow: hidden;
}

.column-header {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 14px;
  border-bottom: 1px solid var(--el-border-color-lighter);
  background: var(--el-bg-color);
  flex-shrink: 0;
}

/* Two hues carry meaning here - red "act now", amber "act soon". Normal and low
   are neutral: blue and green never meant anything on this board, they only made
   the row of dots look like a legend. */
.column-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  flex-shrink: 0;
  background: var(--el-border-color);
}

.column-urgent .column-dot {
  background: var(--el-color-danger);
  box-shadow: 0 0 0 3px var(--el-color-danger-light-8);
}

.column-high .column-dot {
  background: var(--el-color-warning);
  box-shadow: 0 0 0 3px var(--el-color-warning-light-8);
}

/* The group label, not a heading competing with the cards underneath */
.column-title {
  font-weight: 600;
  font-size: 11px;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  color: var(--el-text-color-secondary);
}

.column-count {
  margin-left: auto;
  font-size: 12px;
  color: var(--el-text-color-secondary);
  background: var(--el-fill-color);
  border-radius: 10px;
  padding: 1px 8px;
}

.column-unread {
  font-size: 12px;
  font-weight: 700;
  color: var(--el-color-danger);
  background: var(--el-color-danger-light-9);
  border-radius: 10px;
  padding: 1px 8px;
}

/* the column scrolls, the page does not */
.column-body {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 12px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

/* An empty column says so in one quiet line. The dashed box it used to draw
   spent a whole column of height announcing that there was nothing to see. */
.column-empty {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px 8px;
  font-size: 12px;
  color: var(--el-text-color-regular);
}

/* The fold that holds acknowledged cards. It sits below the unread queue and
   is deliberately quiet: what still needs doing is the board's subject, and a
   read card is only kept within reach, not kept in the way.
   Sticky, because with a long queue the fold would otherwise sit below the
   fold of the scroll area and never be discovered. */
.read-divider {
  position: sticky;
  bottom: 0;
  display: flex;
  align-items: center;
  gap: 6px;
  width: 100%;
  min-height: 32px;
  padding: 6px 10px;
  font-family: inherit;
  font-size: 12px;
  font-weight: 600;
  text-align: left;
  color: var(--el-text-color-regular);
  background: var(--el-fill-color-lighter);
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 8px;
  cursor: pointer;
  transition: border-color 0.15s, background-color 0.15s;
}

.read-divider:hover {
  border-color: var(--el-border-color);
  background: var(--el-fill-color);
}

.read-divider:focus-visible {
  outline: 2px solid var(--el-color-primary);
  outline-offset: 2px;
}

.read-divider-chevron {
  transition: transform 0.15s;
}

.read-divider-chevron.is-open {
  transform: rotate(90deg);
}

.read-divider-count {
  margin-left: auto;
  padding: 0 6px;
  border-radius: 8px;
  color: var(--el-text-color-secondary);
  background: var(--el-fill-color);
}

/* ---- Card ---- */
.notif-card {
  background: var(--el-bg-color);
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 8px;
  padding: 12px;
  cursor: pointer;
  transition: border-color 0.15s, box-shadow 0.15s;
}

/* Token shadow, not a fixed black: the same hover should read in both themes */
.notif-card:hover {
  border-color: var(--el-border-color);
  box-shadow: var(--el-box-shadow-light);
}

/* A read card recedes through its surface and its title weight. Fading the whole
   card with opacity dimmed the very text people need to identify it. */
.notif-card.is-read {
  background: var(--el-fill-color-light);
}

.notif-card.is-read .card-title {
  font-weight: 500;
  color: var(--el-text-color-regular);
}

.card-top {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 6px;
}

.unread-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--el-color-danger);
  flex-shrink: 0;
}

.card-type {
  font-size: 12px;
  color: var(--el-text-color-regular);
  background: var(--el-fill-color);
  border-radius: 4px;
  padding: 1px 6px;
}

.card-time {
  margin-left: auto;
  font-size: 12px;
  color: var(--el-text-color-regular);
  white-space: nowrap;
}

.card-title {
  margin: 0 0 4px 0;
  font-size: 13px;
  font-weight: 600;
  color: var(--el-text-color-primary);
  line-height: 1.4;
  overflow-wrap: anywhere;
}

.card-message {
  margin: 0 0 8px 0;
  font-size: 12px;
  color: var(--el-text-color-regular);
  line-height: 1.5;
  overflow-wrap: anywhere;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.card-actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.card-actions-spacer {
  flex: 1;
}

/* The card's primary action is a real link: it takes focus, shows a pointer and
   can be opened with Enter, which is what the card's click handler cannot offer */
.card-link {
  font-size: 12px;
  font-weight: 500;
  color: var(--el-color-primary);
  text-decoration: none;
  border-radius: 2px;
}

.card-link:hover {
  text-decoration: underline;
}

.card-link:focus-visible {
  outline: 2px solid var(--el-color-primary);
  outline-offset: 2px;
}

/* ---- Board footer: a window that can grow, not a page that turns ---- */
.board-footer {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 12px;
  flex-shrink: 0;
}

.board-footer-count {
  font-size: 12px;
  color: var(--el-text-color-regular);
}

/* ---- Responsive: the four columns fold onto fewer tracks ---- */
@media (max-width: 1280px) {
  .board {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    overflow-y: auto;
  }

  .board-column {
    min-height: 320px;
  }
}

@media (max-width: 720px) {
  .board {
    grid-template-columns: 1fr;
  }

  .toolbar {
    flex-direction: column;
    align-items: stretch;
  }

  .filters {
    justify-content: flex-start;
  }
}

@media (prefers-reduced-motion: reduce) {
  .notif-card,
  .read-divider,
  .read-divider-chevron {
    transition: none;
  }
}
</style>
