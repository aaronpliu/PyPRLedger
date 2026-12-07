<template>
  <div class="notification-preferences-container">
    <el-card>
      <template #header>
        <div class="card-header">
          <h2>{{ t('notifications.preferences_title') }}</h2>
          <div class="header-actions">
            <el-button @click="sendTestEmail" :loading="testingEmail">
              {{ t('notifications.send_test_email') }}
            </el-button>
            <el-button type="primary" @click="saveAllPreferences" :loading="saving">
              {{ t('common.save') }}
            </el-button>
          </div>
        </div>
      </template>

      <el-alert
        :title="t('notifications.preferences_description')"
        type="info"
        :closable="false"
        style="margin-bottom: 20px"
      />

      <div v-loading="loading" class="preferences-list">
        <div
          v-for="pref in preferences"
          :key="pref.notification_type"
          class="preference-item"
        >
          <div class="preference-header">
            <h3>{{ getNotificationTypeLabel(pref.notification_type) }}</h3>
            <p class="preference-description">
              {{ getNotificationTypeDescription(pref.notification_type) }}
            </p>
          </div>

          <div class="preference-channels">
            <el-form label-position="left" label-width="120px">
              <el-form-item :label="t('notifications.channel_in_app')">
                <el-switch
                  v-model="pref.in_app_enabled"
                  :active-text="t('common.enabled')"
                  :inactive-text="t('common.disabled')"
                />
              </el-form-item>

              <el-form-item :label="t('notifications.channel_email')">
                <el-switch
                  v-model="pref.email_enabled"
                  :active-text="t('common.enabled')"
                  :inactive-text="t('common.disabled')"
                />
              </el-form-item>

              <el-form-item :label="t('notifications.channel_slack')">
                <el-switch
                  v-model="pref.slack_enabled"
                  :active-text="t('common.enabled')"
                  :inactive-text="t('common.disabled')"
                  :disabled="!slackConfigured"
                />
                <el-tooltip
                  v-if="!slackConfigured"
                  :content="t('notifications.slack_not_configured')"
                  placement="top"
                >
                  <el-icon class="info-icon"><InfoFilled /></el-icon>
                </el-tooltip>
              </el-form-item>

              <el-divider />

              <el-form-item :label="t('notifications.all_channels')">
                <el-switch
                  :model-value="areAllChannelsEnabled(pref)"
                  @change="(val: boolean) => toggleAllChannels(pref, val)"
                  :active-text="t('common.enable_all')"
                  :inactive-text="t('common.disable_all')"
                />
              </el-form-item>
            </el-form>
          </div>
        </div>

        <el-empty v-if="!loading && preferences.length === 0" :description="t('notifications.no_preferences')" />
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage } from 'element-plus'
import { InfoFilled } from '@element-plus/icons-vue'
import {
  notificationsApi,
  type NotificationPreferenceType,
} from '@/api/notifications'

interface PreferenceDraft {
  notification_type: string
  channel_enabled: boolean
  email_enabled: boolean
  in_app_enabled: boolean
  slack_enabled: boolean
}

const { t } = useI18n()

const loading = ref(false)
const saving = ref(false)
const testingEmail = ref(false)
const preferences = ref<PreferenceDraft[]>([])
const smtpConfigured = ref(true)
const slackConfigured = ref(false)

onMounted(() => {
  loadPreferences()
  checkIntegrations()
})

async function loadPreferences() {
  loading.value = true
  try {
    const [types, existing] = await Promise.all([
      notificationsApi.getPreferenceTypes(),
      notificationsApi.getPreferences(),
    ])
    const byType = new Map(existing.map((pref) => [pref.notification_type, pref]))
    preferences.value = types.map((type: NotificationPreferenceType) => {
      const saved = byType.get(type.notification_type)
      return {
        notification_type: type.notification_type,
        channel_enabled: saved?.channel_enabled ?? true,
        email_enabled: saved?.email_enabled ?? type.default_email_enabled,
        in_app_enabled: saved?.in_app_enabled ?? type.default_in_app_enabled,
        slack_enabled: saved?.slack_enabled ?? type.default_slack_enabled,
      }
    })
  } catch (error) {
    ElMessage.error(t('notifications.load_preferences_error'))
    console.error('Failed to load preferences:', error)
  } finally {
    loading.value = false
  }
}

async function checkIntegrations() {
  smtpConfigured.value = true
  slackConfigured.value = false
}

async function sendTestEmail() {
  testingEmail.value = true
  try {
    await notificationsApi.sendTestNotification({
      type: 'test_email',
      title: t('notifications.test_email_title'),
      message: t('notifications.test_email_message'),
      priority: 'normal',
      channel: 'email',
    })
    ElMessage.success(t('notifications.test_email_sent'))
  } catch (error) {
    ElMessage.error(t('notifications.test_email_error'))
    console.error('Failed to send test email:', error)
  } finally {
    testingEmail.value = false
  }
}

async function saveAllPreferences() {
  saving.value = true
  try {
    const promises = preferences.value.map((pref) =>
      notificationsApi.updatePreference(pref.notification_type, {
        in_app_enabled: pref.in_app_enabled,
        email_enabled: pref.email_enabled,
        slack_enabled: pref.slack_enabled,
      })
    )

    await Promise.all(promises)
    ElMessage.success(t('notifications.preferences_saved'))
  } catch (error) {
    ElMessage.error(t('notifications.save_preferences_error'))
    console.error('Failed to save preferences:', error)
  } finally {
    saving.value = false
  }
}

function areAllChannelsEnabled(pref: PreferenceDraft): boolean {
  return pref.in_app_enabled && pref.email_enabled && pref.slack_enabled
}

function toggleAllChannels(pref: PreferenceDraft, enabled: boolean) {
  pref.in_app_enabled = enabled
  pref.email_enabled = enabled && smtpConfigured.value
  pref.slack_enabled = enabled && slackConfigured.value
}

function getNotificationTypeLabel(type: string): string {
  const labels: Record<string, string> = {
    review_assigned: t('notifications.type_review_assigned'),
    review_completed: t('notifications.type_review_completed'),
    delegation_expiry: t('notifications.type_delegation_expiry'),
    pat_expiry: t('notifications.type_pat_expiry'),
    system_alert: t('notifications.type_system_alert'),
  }
  return labels[type] || type
}

function getNotificationTypeDescription(type: string): string {
  const descriptions: Record<string, string> = {
    review_assigned: t('notifications.desc_review_assigned'),
    review_completed: t('notifications.desc_review_completed'),
    delegation_expiry: t('notifications.desc_delegation_expiry'),
    pat_expiry: t('notifications.desc_pat_expiry'),
    system_alert: t('notifications.desc_system_alert'),
  }
  return descriptions[type] || ''
}
</script>

<style scoped>
.notification-preferences-container {
  padding: 20px;
  max-width: 900px;
  margin: 0 auto;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.card-header h2 {
  margin: 0;
  font-size: 20px;
}

.header-actions {
  display: flex;
  gap: 8px;
}

.preferences-list {
  min-height: 300px;
}

.preference-item {
  padding: 24px;
  border: 1px solid var(--el-border-color-light);
  border-radius: 8px;
  margin-bottom: 16px;
  background: var(--el-bg-color);
}

.preference-item:last-child {
  margin-bottom: 0;
}

.preference-header {
  margin-bottom: 20px;
  padding-bottom: 12px;
  border-bottom: 2px solid var(--el-border-color-lighter);
}

.preference-header h3 {
  margin: 0 0 8px 0;
  font-size: 18px;
  color: var(--el-text-color-primary);
}

.preference-description {
  margin: 0;
  font-size: 14px;
  color: var(--el-text-color-secondary);
  line-height: 1.5;
}

.preference-channels {
  padding-left: 20px;
}

.info-icon {
  margin-left: 8px;
  color: var(--el-color-info);
  cursor: help;
}

.el-form-item {
  margin-bottom: 16px;
}

@media (max-width: 768px) {
  .preference-channels {
    padding-left: 0;
  }
}
</style>
