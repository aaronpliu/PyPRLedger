<template>
  <div class="llm-settings">
    <el-card shadow="hover">
      <template #header>
        <div class="card-header">
          <span>{{ t('admin.systemSettings.llmBase') }}</span>
        </div>
      </template>

      <p class="setting-description llm-card-intro">
        {{ t('admin.systemSettings.llmBaseDesc') }}
      </p>

      <el-form label-width="180px" class="settings-top-form">
        <el-form-item :label="t('admin.systemSettings.llmBaseEnabled')">
          <el-switch
            :model-value="llmSettings.enabled"
            :active-text="t('common.enabled')"
            :inactive-text="t('common.disabled')"
            :loading="llmSaving"
            data-test="llm-base-enabled"
            @change="(value: string | number | boolean) => handleLlmBaseSave({ enabled: Boolean(value) })"
          />
          <div class="setting-description setting-description--below">
            {{ t('admin.systemSettings.llmBaseEnabledDesc') }}
          </div>
        </el-form-item>

        <el-form-item :label="t('admin.systemSettings.llmModel')">
          <el-input
            v-model="llmSettings.model"
            :placeholder="llmEnv.model || t('admin.systemSettings.llmModelPlaceholder')"
            data-test="llm-base-model"
            clearable
            @blur="handleLlmBaseSave({ model: llmSettings.model })"
          />
          <div class="setting-description">
            {{ t('admin.systemSettings.llmModelDesc') }}
          </div>
        </el-form-item>

        <el-form-item :label="t('admin.systemSettings.llmBaseUrl')">
          <el-input
            v-model="llmSettings.base_url"
            :placeholder="llmEnv.base_url || t('admin.systemSettings.llmBaseUrlPlaceholder')"
            data-test="llm-base-url"
            clearable
            @blur="handleLlmBaseSave({ base_url: llmSettings.base_url })"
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
            data-test="llm-base-api-key"
            clearable
            @blur="handleBaseApiKeyBlur"
          />
          <div class="setting-description">
            {{ t('admin.systemSettings.llmApiKeyDesc') }}
          </div>
        </el-form-item>
      </el-form>
    </el-card>

    <el-card
      v-for="item in featureList"
      :key="item.key"
      shadow="hover"
      class="u-mt-20"
    >
      <template #header>
        <div class="card-header">
          <span>{{ item.title }}</span>
          <el-tag
            size="small"
            :type="llmFeatures[item.key].effective.enabled ? 'success' : 'info'"
            effect="plain"
          >
            {{
              llmFeatures[item.key].effective.enabled
                ? t('common.enabled')
                : t('common.disabled')
            }}
          </el-tag>
        </div>
      </template>

      <el-form label-width="180px" class="settings-top-form">
        <el-form-item :label="t('admin.systemSettings.llmFeatureEnabled')">
          <el-switch
            :model-value="llmFeatures[item.key].effective.enabled"
            :active-text="t('common.enabled')"
            :inactive-text="t('common.disabled')"
            :loading="llmSaving"
            :data-test="`llm-feature-enabled-${item.key}`"
            @change="
              (value: string | number | boolean) =>
                handleLlmFeatureSave(item.key, { enabled: Boolean(value) })
            "
          />
          <div class="setting-description setting-description--below">
            {{ item.description }}
          </div>
        </el-form-item>

        <el-form-item :label="t('admin.systemSettings.llmUseBase')">
          <el-switch
            :model-value="llmFeatures[item.key].use_base"
            :loading="llmSaving"
            :data-test="`llm-feature-use-base-${item.key}`"
            @change="
              (value: string | number | boolean) =>
                handleLlmFeatureSave(item.key, { use_base: Boolean(value) })
            "
          />
          <div class="setting-description setting-description--below">
            {{ t('admin.systemSettings.llmUseBaseDesc') }}
          </div>
        </el-form-item>

        <template v-if="!llmFeatures[item.key].use_base">
          <el-form-item :label="t('admin.systemSettings.llmModel')">
            <el-input
              v-model="llmFeatures[item.key].model"
              :placeholder="
                llmFeatures[item.key].effective.model ||
                t('admin.systemSettings.llmModelPlaceholder')
              "
              :data-test="`llm-feature-model-${item.key}`"
              clearable
              @blur="handleLlmFeatureSave(item.key, { model: llmFeatures[item.key].model })"
            />
            <div class="setting-description">
              {{ t('admin.systemSettings.llmModelDesc') }}
            </div>
          </el-form-item>

          <el-form-item :label="t('admin.systemSettings.llmBaseUrl')">
            <el-input
              v-model="llmFeatures[item.key].base_url"
              :placeholder="
                llmFeatures[item.key].effective.base_url ||
                t('admin.systemSettings.llmBaseUrlPlaceholder')
              "
              :data-test="`llm-feature-base-url-${item.key}`"
              clearable
              @blur="handleLlmFeatureSave(item.key, { base_url: llmFeatures[item.key].base_url })"
            />
            <div class="setting-description">
              {{ t('admin.systemSettings.llmBaseUrlDesc') }}
            </div>
          </el-form-item>

          <el-form-item :label="t('admin.systemSettings.llmApiKey')">
            <el-switch
              :model-value="llmFeatures[item.key].api_key_override"
              :active-text="t('admin.systemSettings.llmApiKeyOverrideOn')"
              :inactive-text="t('admin.systemSettings.llmApiKeyOverrideOff')"
              :loading="llmSaving"
              :data-test="`llm-feature-api-key-override-${item.key}`"
              @change="
                (value: string | number | boolean) =>
                  handleLlmFeatureSave(item.key, { api_key_override: Boolean(value) })
              "
            />
            <div class="setting-description setting-description--below">
              {{ t('admin.systemSettings.llmApiKeyOverrideDesc') }}
            </div>
            <div
              v-if="llmFeatures[item.key].api_key_override"
              class="llm-api-key-row"
            >
              <el-input
                v-model="llmFeatureApiKeyInputs[item.key]"
                type="password"
                show-password
                :placeholder="
                  llmFeatures[item.key].has_api_key
                    ? t('admin.systemSettings.llmApiKeyMasked')
                    : t('admin.systemSettings.llmApiKeyNoKeyPlaceholder')
                "
                :data-test="`llm-feature-api-key-${item.key}`"
                @blur="handleLlmFeatureApiKeyBlur(item.key)"
              />
              <el-button
                v-if="llmFeatures[item.key].has_api_key"
                link
                type="danger"
                :loading="llmSaving"
                :data-test="`llm-feature-api-key-clear-${item.key}`"
                @click="clearLlmFeatureApiKey(item.key)"
              >
                {{ t('admin.systemSettings.llmClearApiKey') }}
              </el-button>
            </div>
          </el-form-item>
        </template>
      </el-form>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import type { LlmFeatureKey } from '@/api/rbac'
import { useSystemSettingsContext } from './useSystemSettings'

const { t } = useI18n()
const {
  llmSettings,
  llmEnv,
  llmFeatures,
  llmFeatureApiKeyInputs,
  llmSaving,
  handleLlmBaseSave,
  handleLlmFeatureSave,
  handleLlmFeatureApiKeyBlur,
  clearLlmFeatureApiKey,
} = useSystemSettingsContext()

const featureList = computed<
  Array<{ key: LlmFeatureKey; title: string; description: string }>
>(() => [
  {
    key: 'page_agent',
    title: t('admin.systemSettings.llmPageAgent'),
    description: t('admin.systemSettings.llmEnabledDesc'),
  },
  {
    key: 'release_note_summary',
    title: t('admin.systemSettings.llmReleaseNoteSummary'),
    description: t('admin.systemSettings.llmReleaseNoteSummaryDesc'),
  },
])

const handleBaseApiKeyBlur = async () => {
  if (!llmSettings.value.api_key) return
  await handleLlmBaseSave({ api_key: llmSettings.value.api_key })
}
</script>

<style scoped>
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  font-size: 18px;
  font-weight: 600;
}

.settings-top-form {
  width: 100%;
}

.llm-card-intro {
  margin: 0 0 16px;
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

.llm-api-key-row {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  margin-top: 8px;
}

.llm-api-key-row .el-input {
  flex: 1;
}
</style>
