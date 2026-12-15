<template>
  <el-card shadow="hover">
    <template #header>
      <div class="card-header">
        <span>{{ t('admin.systemSettings.sectionGeneral') }}</span>
      </div>
    </template>

    <el-form label-width="180px" class="settings-top-form">
      <el-form-item :label="t('admin.systemSettings.registrationEnabled')">
        <el-switch
          v-model="settings.registration_enabled"
          :active-text="t('common.enabled')"
          :inactive-text="t('common.disabled')"
          :loading="saving"
          @change="handleRegistrationToggle"
        />
        <div class="setting-description setting-description--below">
          {{ t('admin.systemSettings.registrationEnabledDesc') }}
        </div>
      </el-form-item>
    </el-form>
  </el-card>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import { useSystemSettingsContext } from './useSystemSettings'

const { t } = useI18n()
const { settings, saving, handleRegistrationToggle } = useSystemSettingsContext()
</script>

<style scoped>
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 18px;
  font-weight: 600;
}

.settings-top-form {
  width: 100%;
}

.setting-description {
  margin-top: 8px;
  color: var(--el-text-color-secondary);
  font-size: 13px;
  line-height: 1.5;
}

.setting-description--below {
  flex: 0 0 100%;
  width: 100%;
  margin-top: 6px;
}
</style>
