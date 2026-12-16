<template>
  <el-card shadow="hover">
    <template #header>
      <div class="card-header">
        <span>{{ t('admin.systemSettings.notificationPreferences') }}</span>
      </div>
    </template>

    <p class="setting-description notification-preferences-intro">
      {{ t('admin.systemSettings.notificationPreferencesDesc') }}
    </p>

    <div v-loading="notificationPreferencesLoading" class="notification-preferences">
      <div
        v-for="(flags, notificationType) in notificationPreferences"
        :key="notificationType"
        class="notification-preference-item"
      >
        <div class="notification-preference-header">
          <h3>{{ notificationTypeLabel(notificationType) }}</h3>
          <p>{{ notificationTypeDescription(notificationType) }}</p>
        </div>

        <el-form label-position="left" label-width="120px">
          <el-form-item :label="t('notifications.channel_email')">
            <el-switch
              v-model="flags.email_enabled"
              :active-text="t('common.enabled')"
              :inactive-text="t('common.disabled')"
            />
          </el-form-item>
        </el-form>
      </div>

      <div class="notification-preference-actions">
        <el-button :loading="testEmailSending" @click="sendTestEmail">
          {{ t('notifications.send_test_email') }}
        </el-button>
        <el-button
          type="primary"
          :loading="notificationPreferencesSaving"
          @click="saveNotificationPreferences"
        >
          {{ t('common.save') }}
        </el-button>
      </div>

      <el-divider />

      <EmailDeliveryEditor />
    </div>
  </el-card>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import { useSystemSettingsContext } from './useSystemSettings'
import EmailDeliveryEditor from './EmailDeliveryEditor.vue'

const { t } = useI18n()
const {
  notificationPreferences,
  notificationPreferencesLoading,
  notificationPreferencesSaving,
  testEmailSending,
  saveNotificationPreferences,
  sendTestEmail,
} = useSystemSettingsContext()

const NOTIFICATION_TYPE_LABEL_KEYS: Record<string, string> = {
  review_assigned: 'notifications.type_review_assigned',
  review_completed: 'notifications.type_review_completed',
  delegation_expiry: 'notifications.type_delegation_expiry',
  pat_expiry: 'notifications.type_pat_expiry',
  system_alert: 'notifications.type_system_alert',
}

const NOTIFICATION_TYPE_DESCRIPTION_KEYS: Record<string, string> = {
  review_assigned: 'notifications.desc_review_assigned',
  review_completed: 'notifications.desc_review_completed',
  delegation_expiry: 'notifications.desc_delegation_expiry',
  pat_expiry: 'notifications.desc_pat_expiry',
  system_alert: 'notifications.desc_system_alert',
}

function notificationTypeLabel(type: string): string {
  return t(NOTIFICATION_TYPE_LABEL_KEYS[type] ?? type)
}

function notificationTypeDescription(type: string): string {
  const key = NOTIFICATION_TYPE_DESCRIPTION_KEYS[type]
  return key ? t(key) : ''
}
</script>

<style scoped>
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 18px;
  font-weight: 600;
}

.setting-description {
  margin-top: 8px;
  color: var(--el-text-color-secondary);
  font-size: 13px;
  line-height: 1.5;
}

.notification-preferences-intro {
  margin: 0 0 16px;
}

.notification-preference-item {
  padding: 16px;
  margin-bottom: 12px;
  border: 1px solid var(--el-border-color-light);
  border-radius: 8px;
}

.notification-preference-header h3 {
  margin: 0 0 4px;
  font-size: 15px;
}

.notification-preference-header p {
  margin: 0 0 12px;
  font-size: 13px;
  color: var(--el-text-color-secondary);
}

.notification-preference-actions {
  display: flex;
  gap: 8px;
  justify-content: flex-end;
}
</style>
