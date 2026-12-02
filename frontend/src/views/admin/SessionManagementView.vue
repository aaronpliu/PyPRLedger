<template>
  <div class="session-management">
    <el-card>
      <template #header>
        <div class="card-header">
          <div>
            <h1>{{ t('admin.sessions.title') }}</h1>
            <p class="card-subtitle">{{ t('admin.sessions.subtitle') }}</p>
          </div>
          <el-button type="primary" :loading="loading" @click="loadSessions">
            {{ t('common.refresh') }}
          </el-button>
        </div>
      </template>

      <el-form :inline="true" class="filter-form" @submit.prevent>
        <el-form-item :label="t('admin.sessions.username')">
          <el-input
            v-model="usernameFilter"
            clearable
            :placeholder="t('admin.sessions.filter_username')"
            style="width: 220px"
            @keyup.enter="loadSessions"
          />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="loadSessions">{{ t('common.search') }}</el-button>
          <el-button @click="resetFilters">{{ t('common.reset') }}</el-button>
        </el-form-item>
      </el-form>

      <el-alert
        :title="t('admin.sessions.alert')"
        type="info"
        :closable="false"
        show-icon
        class="session-alert"
      />

      <el-table :data="sessions" v-loading="loading" stripe>
        <el-table-column prop="auth_user_id" :label="t('admin.sessions.user_id')" width="100" />
        <el-table-column prop="username" :label="t('admin.sessions.username')" width="180" />
        <el-table-column :label="t('admin.sessions.session')" min-width="240">
          <template #default="{ row }">
            <div class="session-id-cell">
              <span class="session-id">{{ row.session_id }}</span>
              <el-tag v-if="row.is_current" size="small" type="success">{{ t('admin.sessions.current') }}</el-tag>
            </div>
          </template>
        </el-table-column>
        <el-table-column :label="t('admin.sessions.created')" width="180">
          <template #default="{ row }">
            {{ formatDate(row.created_at) }}
          </template>
        </el-table-column>
        <el-table-column :label="t('admin.sessions.last_activity')" width="180">
          <template #default="{ row }">
            {{ formatDate(row.last_activity_at) }}
          </template>
        </el-table-column>
        <el-table-column :label="t('admin.sessions.ip_address')" width="150">
          <template #default="{ row }">
            {{ row.ip_address || '-' }}
          </template>
        </el-table-column>
        <el-table-column :label="t('admin.sessions.device')" min-width="260">
          <template #default="{ row }">
            <div class="device-cell" :title="getDeviceDetails(row).rawUserAgent || ''">
              <div class="device-label-row">
                <el-icon class="device-icon"><component :is="getDeviceIcon(row)" /></el-icon>
                <span class="device-label">{{ getDeviceDetails(row).label }}</span>
                <el-tag v-if="row.is_current" size="small" type="primary">{{ t('admin.sessions.this_device') }}</el-tag>
                <el-tag
                  v-if="getDeviceDetails(row).precision === 'approximate'"
                  size="small"
                  type="info"
                  effect="plain"
                  title="This browser reports no client hints, so these values are read from its user agent and may be out of date."
                >
                  {{ t('admin.sessions.approximate') }}
                </el-tag>
              </div>
              <div class="device-meta">
                {{ getDeviceDetails(row).browserLabel }} · {{ getDeviceDetails(row).osLabel }}
              </div>
            </div>
          </template>
        </el-table-column>
        <el-table-column :label="t('admin.sessions.idle_remaining')" width="190">
          <template #default="{ row }">
            <el-tag :type="getExpiryTagType(row.expires_in_seconds)">
              {{ formatDuration(row.expires_in_seconds) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column :label="t('common.actions')" width="140" fixed="right">
          <template #default="{ row }">
            <el-button
              size="small"
              type="danger"
              :disabled="revokingSessionId === row.session_id"
              @click="handleRevoke(row)"
            >
              {{ revokingSessionId === row.session_id ? t('admin.sessions.revoking') : t('admin.sessions.revoke') }}
            </el-button>
          </template>
        </el-table-column>
      </el-table>

      <el-empty
        v-if="!loading && sessions.length === 0"
        :description="t('admin.sessions.empty')"
      />
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Cellphone, Monitor } from '@element-plus/icons-vue'
import dayjs from 'dayjs'
import { authApi } from '@/api/auth'
import type { AuthSession } from '@/types'
import { describeSession } from '@/utils/device'

const { t } = useI18n()

const loading = ref(false)
const sessions = ref<AuthSession[]>([])
const usernameFilter = ref('')
const revokingSessionId = ref<string | null>(null)

const formatDate = (dateStr: string) => {
  return dayjs(dateStr).format('YYYY-MM-DD HH:mm:ss')
}

const getDeviceDetails = (session: AuthSession) => {
  return describeSession(session.device, session.user_agent)
}

const getDeviceIcon = (session: AuthSession) => {
  const category = getDeviceDetails(session).category
  if (category === 'mobile') return Cellphone
  if (category === 'tablet') return Cellphone
  return Monitor
}

const formatDuration = (seconds: number) => {
  const totalSeconds = Math.max(seconds, 0)
  const hours = Math.floor(totalSeconds / 3600)
  const minutes = Math.floor((totalSeconds % 3600) / 60)
  const remainingSeconds = totalSeconds % 60

  if (hours > 0) {
    return `${hours}h ${minutes}m`
  }

  if (minutes > 0) {
    return `${minutes}m ${remainingSeconds}s`
  }

  return `${remainingSeconds}s`
}

const getExpiryTagType = (seconds: number) => {
  if (seconds <= 300) {
    return 'danger'
  }
  if (seconds <= 1800) {
    return 'warning'
  }
  return 'success'
}

const loadSessions = async () => {
  loading.value = true
  try {
    const username = usernameFilter.value.trim() || undefined
    sessions.value = await authApi.getSessions(undefined, username)
  } catch (error) {
    const message = error instanceof Error ? error.message : t('admin.sessions.load_failed')
    ElMessage.error(message)
    sessions.value = []
  } finally {
    loading.value = false
  }
}

const resetFilters = () => {
  usernameFilter.value = ''
  loadSessions()
}

const handleRevoke = async (session: AuthSession) => {
  try {
    await ElMessageBox.confirm(
      t('admin.sessions.revoke_confirm', { username: session.username, id: session.session_id }),
      t('admin.sessions.revoke_confirm_title'),
      { type: 'warning' }
    )

    revokingSessionId.value = session.session_id
    await authApi.revokeSession(session.session_id)
    ElMessage.success(t('admin.sessions.revoked'))
    await loadSessions()
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error(t('admin.sessions.revoke_failed'))
    }
  } finally {
    revokingSessionId.value = null
  }
}

onMounted(() => {
  loadSessions()
})
</script>

<style scoped>
.session-management {
  padding: 20px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 16px;
}

.card-header h1 {
  margin: 0;
  font-size: 20px;
}

.card-subtitle {
  margin: 6px 0 0;
  color: var(--el-text-color-secondary);
  font-size: 13px;
}

.filter-form {
  margin-bottom: 16px;
}

.session-alert {
  margin-bottom: 16px;
}

.session-id-cell {
  display: flex;
  align-items: center;
  gap: 8px;
}

.session-id {
  font-family: 'Consolas', 'Courier New', monospace;
  font-size: 12px;
  word-break: break-all;
}

.device-cell {
  min-width: 0;
}

.device-label-row {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.device-icon {
  color: var(--el-color-primary);
  flex-shrink: 0;
}

.device-label {
  min-width: 0;
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.device-meta {
  color: var(--el-text-color-secondary);
  font-size: 12px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
</style>