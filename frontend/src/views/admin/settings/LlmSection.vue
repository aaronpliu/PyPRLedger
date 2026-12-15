<template>
  <el-card shadow="hover">
    <template #header>
      <div class="card-header">
        <span>{{ t('admin.systemSettings.llmSettings') }}</span>
      </div>
    </template>

    <el-form label-width="180px" class="settings-top-form">
      <el-form-item :label="t('admin.systemSettings.llmEnabled')">
        <el-switch
          v-model="llmSettings.enabled"
          :active-text="t('common.enabled')"
          :inactive-text="t('common.disabled')"
          :loading="llmSaving"
          @change="handleLlmSave"
        />
        <div class="setting-description setting-description--below">
          {{ t('admin.systemSettings.llmEnabledDesc') }}
        </div>
      </el-form-item>

      <el-form-item :label="t('admin.systemSettings.llmModel')">
        <el-input
          v-model="llmSettings.model"
          :placeholder="t('admin.systemSettings.llmModelPlaceholder')"
          clearable
          @blur="handleLlmSave"
        />
        <div class="setting-description">
          {{ t('admin.systemSettings.llmModelDesc') }}
        </div>
      </el-form-item>

      <el-form-item :label="t('admin.systemSettings.llmBaseUrl')">
        <el-input
          v-model="llmSettings.base_url"
          :placeholder="t('admin.systemSettings.llmBaseUrlPlaceholder')"
          clearable
          @blur="handleLlmSave"
        />
        <div class="setting-description">
          {{ t('admin.systemSettings.llmBaseUrlDesc') }}
        </div>
      </el-form-item>

      <el-form-item :label="t('admin.systemSettings.llmApiKey')">
        <el-input
          v-model="llmSettings.api_key"
          type="password"
          show-password
          :placeholder="
            llmSettings.has_api_key
              ? t('admin.systemSettings.llmApiKeyMasked')
              : t('admin.systemSettings.llmApiKeyPlaceholder')
          "
          clearable
          @blur="handleLlmSave"
        />
        <div class="setting-description">
          {{ t('admin.systemSettings.llmApiKeyDesc') }}
        </div>
      </el-form-item>
    </el-form>
  </el-card>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import { useSystemSettingsContext } from './useSystemSettings'

const { t } = useI18n()
const { llmSettings, llmSaving, handleLlmSave } = useSystemSettingsContext()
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
