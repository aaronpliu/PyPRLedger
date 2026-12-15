<template>
  <div v-loading="emailDeliveryLoading" class="email-delivery">
    <div class="notification-preference-header">
      <h3>{{ t('admin.systemSettings.emailDelivery') }}</h3>
      <p>{{ t('admin.systemSettings.emailDeliveryDesc') }}</p>
    </div>

    <div class="email-delivery-tokens">
      <span class="email-delivery-tokens__label">
        {{ t('admin.systemSettings.emailDeliveryPlaceholders') }}
      </span>
      <code
        v-for="name in emailDeliveryPlaceholders"
        :key="name"
        class="email-delivery-token"
      >{{ emailDeliveryPlaceholderLabel(name) }}</code>
    </div>
    <div class="email-delivery-tokens">
      <span class="email-delivery-tokens__label">
        {{ t('admin.systemSettings.emailDeliveryHeaderPlaceholders') }}
      </span>
      <code
        v-for="name in emailDeliveryHeaderPlaceholders"
        :key="name"
        class="email-delivery-token"
      >{{ emailDeliveryPlaceholderLabel(name) }}</code>
    </div>

    <div
      class="email-delivery-editor"
      :class="{ 'email-delivery-editor--invalid': emailDeliveryJsonError }"
    >
      <div class="email-delivery-editor__bar">
        <span class="email-delivery-editor__language">JSON</span>
        <el-tag size="small" effect="plain" type="info">
          {{
            emailDeliveryIsCustom
              ? t('admin.systemSettings.emailDeliveryCustom')
              : t('admin.systemSettings.emailDeliveryFromEnv')
          }}
        </el-tag>
        <el-tag
          v-if="emailDeliveryHasText && !emailDeliveryJsonError"
          type="success"
          size="small"
          effect="plain"
        >
          {{ t('admin.systemSettings.emailDeliveryValid') }}
        </el-tag>
        <el-tag v-else-if="emailDeliveryJsonError" type="danger" size="small" effect="plain">
          {{ t('admin.systemSettings.emailDeliveryInvalid') }}
        </el-tag>
        <el-tag v-if="emailDeliveryDirty" type="warning" size="small" effect="plain">
          {{ t('admin.systemSettings.emailDeliveryUnsaved') }}
        </el-tag>
        <span v-if="emailDeliveryHasText" class="email-delivery-editor__meta">
          {{
            t('admin.systemSettings.emailDeliveryLineCount', {
              count: emailDeliveryLineCount,
            })
          }}
        </span>
      </div>
      <el-input
        v-model="emailDeliveryDraft"
        type="textarea"
        :rows="20"
        :aria-label="t('admin.systemSettings.emailDelivery')"
        spellcheck="false"
        class="email-delivery-editor__input"
        data-test="email-delivery-editor"
      />
      <p
        v-if="emailDeliveryJsonError"
        class="email-delivery-editor__error"
        data-test="email-delivery-error"
      >
        {{ emailDeliveryJsonError }}
      </p>
    </div>

    <div class="email-delivery-actions">
      <el-button
        :icon="MagicStick"
        :disabled="!emailDeliveryHasText || !!emailDeliveryJsonError"
        data-test="email-delivery-format"
        @click="formatEmailDelivery"
      >
        {{ t('admin.systemSettings.emailDeliveryFormat') }}
      </el-button>
      <span class="email-delivery-actions__spacer" />
      <el-button
        type="danger"
        plain
        :icon="RefreshLeft"
        :loading="emailDeliveryResetting"
        data-test="email-delivery-reset"
        @click="resetEmailDelivery"
      >
        {{ t('admin.systemSettings.emailDeliveryReset') }}
      </el-button>
      <el-button
        type="primary"
        :icon="Check"
        :loading="emailDeliverySaving"
        :disabled="!emailDeliveryDirty || !!emailDeliveryJsonError"
        data-test="email-delivery-save"
        @click="saveEmailDelivery"
      >
        {{ t('common.save') }}
      </el-button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { Check, MagicStick, RefreshLeft } from '@element-plus/icons-vue'
import { useI18n } from 'vue-i18n'
import { useSystemSettingsContext } from './useSystemSettings'

const { t } = useI18n()
const {
  emailDeliveryDraft,
  emailDeliveryIsCustom,
  emailDeliveryPlaceholders,
  emailDeliveryHeaderPlaceholders,
  emailDeliveryLoading,
  emailDeliverySaving,
  emailDeliveryResetting,
  emailDeliveryHasText,
  emailDeliveryDirty,
  emailDeliveryLineCount,
  emailDeliveryJsonError,
  emailDeliveryPlaceholderLabel,
  formatEmailDelivery,
  resetEmailDelivery,
  saveEmailDelivery,
} = useSystemSettingsContext()
</script>

<style scoped>
.notification-preference-header h3 {
  margin: 0 0 4px;
  font-size: 15px;
}

.notification-preference-header p {
  margin: 0 0 12px;
  font-size: 13px;
  color: var(--el-text-color-secondary);
}

.email-delivery-tokens {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  margin: 0 0 8px;
  color: var(--el-text-color-secondary);
  font-size: 13px;
}

.email-delivery-tokens + .email-delivery-tokens {
  margin-bottom: 14px;
}

.email-delivery-tokens__label {
  margin-right: 2px;
}

.email-delivery-token {
  padding: 1px 6px;
  border: 1px solid var(--el-border-color-light);
  border-radius: 4px;
  background: var(--el-fill-color-light);
  color: var(--el-text-color-regular);
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 12px;
}

.email-delivery-editor {
  overflow: hidden;
  border: 1px solid var(--el-border-color);
  border-radius: 8px;
  background: var(--el-fill-color-blank);
  transition: border-color 0.2s ease, box-shadow 0.2s ease;
}

.email-delivery-editor:focus-within {
  border-color: var(--el-color-primary);
  box-shadow: 0 0 0 1px var(--el-color-primary);
}

.email-delivery-editor--invalid,
.email-delivery-editor--invalid:focus-within {
  border-color: var(--el-color-danger-light-3);
  box-shadow: none;
}

.email-delivery-editor__bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  padding: 8px 12px;
  border-bottom: 1px solid var(--el-border-color-lighter);
  background: var(--el-fill-color-light);
}

.email-delivery-editor__language {
  color: var(--el-text-color-secondary);
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.06em;
}

.email-delivery-editor__meta {
  margin-left: auto;
  color: var(--el-text-color-secondary);
  font-size: 12px;
}

.email-delivery-editor__input :deep(.el-textarea__inner) {
  min-height: 360px;
  padding: 12px 14px;
  border: none;
  border-radius: 0;
  background: transparent;
  box-shadow: none;
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 13px;
  line-height: 1.6;
  tab-size: 2;
  resize: vertical;
}

.email-delivery-editor__error {
  margin: 0;
  padding: 8px 14px;
  border-top: 1px solid var(--el-color-danger-light-7);
  background: var(--el-color-danger-light-9);
  color: var(--el-color-danger);
  font-size: 12px;
  line-height: 1.5;
}

.email-delivery-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  margin-top: 12px;
}

.email-delivery-actions__spacer {
  flex: 1;
}
</style>
