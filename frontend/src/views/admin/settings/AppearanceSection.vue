<template>
  <div class="settings-appearance">
    <el-card shadow="hover">
      <template #header>
        <div class="card-header">
          <span>{{ t('admin.systemSettings.banner') }}</span>
        </div>
      </template>

      <div class="banner-toolbar">
        <el-button type="primary" data-test="banner-add" @click="openEditor()">
          <el-icon><Plus /></el-icon>
          {{ t('admin.systemSettings.bannerAddShort') }}
        </el-button>
      </div>

      <el-empty
        v-if="banners.length === 0"
        :description="t('admin.systemSettings.bannerEmpty')"
        :image-size="60"
      />

      <el-table v-else :data="banners" row-key="id">
        <el-table-column :label="t('admin.systemSettings.bannerContent')" min-width="240">
          <template #default="{ row }">
            <span class="banner-content-cell" :title="row.content">{{ row.content }}</span>
          </template>
        </el-table-column>

        <el-table-column :label="t('admin.systemSettings.bannerLevel')" width="110">
          <template #default="{ row }">
            <el-tag size="small" :type="row.level">{{ levelLabel(row.level) }}</el-tag>
          </template>
        </el-table-column>

        <el-table-column :label="t('admin.systemSettings.bannerWindow')" min-width="200">
          <template #default="{ row }">
            <span class="banner-window-text">{{ windowLabel(row) }}</span>
          </template>
        </el-table-column>

        <el-table-column
          :label="t('admin.systemSettings.bannerPriority')"
          width="90"
          align="center"
        >
          <template #default="{ row }">{{ row.priority }}</template>
        </el-table-column>

        <el-table-column :label="t('admin.systemSettings.bannerStatus')" width="210">
          <template #default="{ row }">
            <el-switch
              :model-value="row.enabled"
              :disabled="bannerSaving"
              :active-text="t('common.enabled')"
              :inactive-text="t('common.disabled')"
              data-test="banner-enabled"
              @change="(value: string | number | boolean) => toggleBannerEnabled(row, value as boolean)"
            />
          </template>
        </el-table-column>

        <el-table-column
          :label="t('admin.systemSettings.bannerActions')"
          width="90"
          align="right"
        >
          <template #default="{ row, $index }">
            <el-tooltip :content="t('common.edit')" placement="top">
              <el-button link type="primary" data-test="banner-edit" @click="openEditor(row)">
                <el-icon><Edit /></el-icon>
              </el-button>
            </el-tooltip>
            <el-tooltip :content="t('common.delete')" placement="top">
              <el-button link type="danger" data-test="banner-remove" @click="confirmRemove($index)">
                <el-icon><Delete /></el-icon>
              </el-button>
            </el-tooltip>
          </template>
        </el-table-column>
      </el-table>

      <el-dialog
        v-model="editorVisible"
        append-to-body
        :title="editingId ? t('admin.systemSettings.bannerEdit') : t('admin.systemSettings.bannerAdd')"
        width="560px"
        :close-on-click-modal="false"
      >
        <el-form v-if="editing" label-width="150px">
          <el-form-item :label="t('admin.systemSettings.bannerEnabled')">
            <el-switch
              v-model="editing.enabled"
              :active-text="t('common.enabled')"
              :inactive-text="t('common.disabled')"
            />
          </el-form-item>

          <el-form-item :label="t('admin.systemSettings.bannerContent')" required>
            <el-input
              v-model="editing.content"
              type="textarea"
              :rows="2"
              :placeholder="t('admin.systemSettings.bannerContentPlaceholder')"
              clearable
            />
          </el-form-item>

          <el-form-item :label="t('admin.systemSettings.bannerLevel')">
            <el-radio-group v-model="editing.level">
              <el-radio-button value="info">
                {{ t('admin.systemSettings.bannerLevelInfo') }}
              </el-radio-button>
              <el-radio-button value="warning">
                {{ t('admin.systemSettings.bannerLevelWarning') }}
              </el-radio-button>
              <el-radio-button value="success">
                {{ t('admin.systemSettings.bannerLevelSuccess') }}
              </el-radio-button>
            </el-radio-group>
          </el-form-item>

          <el-form-item :label="t('admin.systemSettings.bannerPriority')">
            <el-input-number v-model="editing.priority" :min="0" :max="99" />
            <div class="setting-description">
              {{ t('admin.systemSettings.bannerPriorityDesc') }}
            </div>
          </el-form-item>

          <el-form-item :label="t('admin.systemSettings.bannerDateRange')">
            <div class="banner-window">
              <el-date-picker
                v-model="editing.start_date"
                type="datetime"
                :placeholder="t('admin.systemSettings.bannerStart')"
                value-format="YYYY-MM-DDTHH:mm:ssZ"
              />
              <span class="banner-window-separator">—</span>
              <el-date-picker
                v-model="editing.end_date"
                type="datetime"
                :placeholder="t('admin.systemSettings.bannerEnd')"
                value-format="YYYY-MM-DDTHH:mm:ssZ"
              />
            </div>
            <div class="setting-description">
              {{ t('admin.systemSettings.bannerDateRangeDesc') }}
            </div>
          </el-form-item>

          <el-form-item :label="t('admin.systemSettings.bannerLink')">
            <el-input
              v-model="editing.link_url"
              :placeholder="t('admin.systemSettings.bannerLinkUrl')"
              clearable
            />
            <el-input
              v-model="editing.link_label"
              class="banner-link-label"
              :placeholder="t('admin.systemSettings.bannerLinkLabel')"
              clearable
            />
            <div class="setting-description">
              {{ t('admin.systemSettings.bannerLinkDesc') }}
            </div>
          </el-form-item>

          <el-form-item
            v-if="editing.content.trim()"
            :label="t('admin.systemSettings.bannerPreview')"
          >
            <div class="banner-preview-box">
              <el-alert
                :title="editing.content"
                :type="editing.level"
                show-icon
                :closable="false"
              />
            </div>
          </el-form-item>
        </el-form>

        <template #footer>
          <el-button @click="editorVisible = false">{{ t('common.cancel') }}</el-button>
          <el-button
            type="primary"
            data-test="banner-save"
            :loading="bannerSaving"
            @click="saveEditor"
          >
            {{ t('common.save') }}
          </el-button>
        </template>
      </el-dialog>
    </el-card>

    <el-card shadow="hover" class="u-mt-20">
      <template #header>
        <div class="card-header">
          <span>{{ t('admin.systemSettings.festival') }}</span>
          <el-tag v-if="festivalActiveToday" type="success" size="small" data-test="festival-state">
            {{ t('admin.systemSettings.festivalActiveToday') }}
          </el-tag>
        </div>
      </template>
      <div class="setting-description">
        {{ t('admin.systemSettings.festivalDesc') }}
      </div>

      <div class="banner-toolbar">
        <el-button
          type="primary"
          :disabled="festivals.length >= 10"
          data-test="festival-add"
          @click="openFestivalEditor()"
        >
          <el-icon><Plus /></el-icon>
          {{ t('admin.systemSettings.festivalAddShort') }}
        </el-button>
      </div>

      <el-empty
        v-if="festivals.length === 0"
        :description="t('admin.systemSettings.festivalEmpty')"
        :image-size="60"
      />

      <el-table v-else :data="festivals" row-key="id">
        <el-table-column :label="t('admin.systemSettings.festivalEffect')" min-width="170">
          <template #default="{ row }">
            <el-tag size="small" :type="row.effect === 'custom' ? 'warning' : 'info'">
              {{ effectLabel(row.effect) }}
            </el-tag>
            <span v-if="row.effect === 'custom' && row.custom_name" class="festival-name-cell">
              {{ row.custom_name }}
            </span>
          </template>
        </el-table-column>

        <el-table-column :label="t('admin.systemSettings.festivalWindow')" min-width="190">
          <template #default="{ row }">
            <span class="banner-window-text">{{ festivalWindowLabel(row) }}</span>
          </template>
        </el-table-column>

        <el-table-column :label="t('admin.systemSettings.festivalPlayback')" width="130" align="center">
          <template #default="{ row }">{{ row.duration_seconds }}s × {{ row.speed }}x</template>
        </el-table-column>

        <el-table-column :label="t('admin.systemSettings.bannerStatus')" width="210">
          <template #default="{ row }">
            <el-switch
              :model-value="row.enabled"
              :disabled="festivalSaving"
              :active-text="t('common.enabled')"
              :inactive-text="t('common.disabled')"
              data-test="festival-enabled"
              @change="(value: string | number | boolean) => toggleFestivalEnabled(row, value as boolean)"
            />
          </template>
        </el-table-column>

        <el-table-column
          :label="t('admin.systemSettings.bannerActions')"
          width="120"
          align="right"
        >
          <template #default="{ row }">
            <el-tooltip :content="t('admin.systemSettings.festivalPreview')" placement="top">
              <el-button
                link
                type="primary"
                :disabled="!row.enabled"
                data-test="festival-preview"
                @click="previewFestival(row)"
              >
                <el-icon><VideoPlay /></el-icon>
              </el-button>
            </el-tooltip>
            <el-tooltip :content="t('common.edit')" placement="top">
              <el-button link type="primary" data-test="festival-edit" @click="openFestivalEditor(row)">
                <el-icon><Edit /></el-icon>
              </el-button>
            </el-tooltip>
            <el-tooltip :content="t('common.delete')" placement="top">
              <el-button link type="danger" data-test="festival-delete" @click="confirmFestivalRemove(row)">
                <el-icon><Delete /></el-icon>
              </el-button>
            </el-tooltip>
          </template>
        </el-table-column>
      </el-table>

      <el-dialog
        v-model="festivalEditorVisible"
        append-to-body
        :title="
          festivalEditingId
            ? t('admin.systemSettings.festivalEdit')
            : t('admin.systemSettings.festivalAdd')
        "
        width="560px"
        :close-on-click-modal="false"
      >
        <el-form v-if="festivalEditing" label-width="150px" data-test="festival-form">
          <el-form-item :label="t('admin.systemSettings.festivalEnabled')">
            <el-switch v-model="festivalEditing.enabled" data-test="festival-enabled" />
          </el-form-item>
          <el-form-item :label="t('admin.systemSettings.festivalEffect')">
            <el-select
              v-model="festivalEditing.effect"
              :disabled="!festivalEditing.enabled"
              class="festival-control"
              data-test="festival-effect"
            >
              <el-option :label="t('admin.systemSettings.festivalEffectChristmas')" value="christmas" />
              <el-option :label="t('admin.systemSettings.festivalEffectSpringFestival')" value="spring_festival" />
              <el-option :label="t('admin.systemSettings.festivalEffectMidAutumn')" value="mid_autumn" />
              <el-option :label="t('admin.systemSettings.festivalEffectNewYear')" value="new_year" />
              <el-option :label="t('admin.systemSettings.festivalCustomEffect')" value="custom" />
            </el-select>
          </el-form-item>

          <template v-if="festivalEditing.effect === 'custom'">
            <el-form-item :label="t('admin.systemSettings.festivalCustomName')">
              <el-input
                v-model="festivalEditing.custom_name"
                maxlength="60"
                :disabled="!festivalEditing.enabled"
                :placeholder="t('admin.systemSettings.festivalCustomNamePlaceholder')"
                class="festival-control"
                data-test="festival-custom-name"
              />
              <div class="setting-description">
                {{ t('admin.systemSettings.festivalCustomNameDesc') }}
              </div>
            </el-form-item>
            <el-form-item :label="t('admin.systemSettings.festivalCustomEmoji')">
              <el-input
                v-model="festivalEditing.custom_emoji"
                maxlength="8"
                :disabled="!festivalEditing.enabled"
                placeholder="🎉"
                data-test="festival-custom-emoji"
                style="width: 120px;"
              />
              <div class="setting-description">
                {{ t('admin.systemSettings.festivalCustomEmojiDesc') }}
              </div>
            </el-form-item>
            <el-form-item :label="t('admin.systemSettings.festivalCustomColors')">
              <div class="custom-colors">
                <div
                  v-for="(_, idx) in festivalEditing.custom_colors"
                  :key="idx"
                  class="custom-color-row"
                >
                  <el-color-picker
                    v-model="festivalEditing.custom_colors[idx]"
                    :disabled="!festivalEditing.enabled"
                    :data-test="`festival-custom-color-${idx}`"
                  />
                  <el-button
                    link
                    type="danger"
                    :disabled="!festivalEditing.enabled"
                    @click="festivalEditing.custom_colors.splice(idx, 1)"
                  >
                    ✕
                  </el-button>
                </div>
                <el-button
                  size="small"
                  :disabled="!festivalEditing.enabled || festivalEditing.custom_colors.length >= 6"
                  data-test="festival-custom-color-add"
                  @click="festivalEditing.custom_colors.push('#ef4444')"
                >
                  {{ t('admin.systemSettings.festivalCustomColorsAdd') }}
                </el-button>
              </div>
              <div class="setting-description">
                {{ t('admin.systemSettings.festivalCustomColorsDesc') }}
              </div>
            </el-form-item>
          </template>
          <el-form-item :label="t('admin.systemSettings.festivalWindow')">
            <el-date-picker
              v-model="festivalRange"
              type="daterange"
              value-format="YYYY-MM-DD"
              :disabled="!festivalEditing.enabled"
              class="festival-control"
              data-test="festival-window"
            />
            <div class="setting-description">
              {{ t('admin.systemSettings.festivalWindowDesc') }}
            </div>
          </el-form-item>
          <div class="festival-pair">
            <el-form-item :label="t('admin.systemSettings.festivalDuration')">
              <el-slider
                v-model="festivalEditing.duration_seconds"
                :min="5"
                :max="120"
                :step="1"
                :disabled="!festivalEditing.enabled"
                show-input
                input-size="small"
                data-test="festival-duration"
              />
              <div class="setting-description">
                {{ t('admin.systemSettings.festivalDurationDesc') }}
              </div>
            </el-form-item>
            <el-form-item :label="t('admin.systemSettings.festivalSpeed')">
              <el-slider
                v-model="festivalEditing.speed"
                :min="0.2"
                :max="3"
                :step="0.1"
                :disabled="!festivalEditing.enabled"
                show-input
                input-size="small"
                data-test="festival-speed"
              />
              <div class="setting-description">
                {{ t('admin.systemSettings.festivalSpeedDesc') }}
              </div>
            </el-form-item>
          </div>
        </el-form>

        <template #footer>
          <el-button @click="festivalEditorVisible = false">{{ t('common.cancel') }}</el-button>
          <el-button
            type="primary"
            :loading="festivalSaving"
            data-test="festival-save"
            @click="saveFestivalEditor"
          >
            {{ t('common.save') }}
          </el-button>
        </template>
      </el-dialog>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Delete, Edit, Plus, VideoPlay } from '@element-plus/icons-vue'
import { useI18n } from 'vue-i18n'
import dayjs from 'dayjs'
import {
  createBanner,
  createFestivalItem,
  type BannerItem,
  type BannerLevel,
  type FestivalConfig,
  type FestivalEffect,
} from '@/api/rbac'
import { useSystemSettingsContext } from './useSystemSettings'

const { t } = useI18n()
const {
  banners,
  bannerSaving,
  festivals,
  festivalSaving,
  festivalActiveToday,
  normalizeBanner,
  persistBanners,
  persistFestivals,
} = useSystemSettingsContext()

const editorVisible = ref(false)
const editing = ref<BannerItem | null>(null)
const editingId = ref<string | null>(null)

const LEVEL_LABEL_KEYS: Record<BannerLevel, string> = {
  info: 'admin.systemSettings.bannerLevelInfo',
  warning: 'admin.systemSettings.bannerLevelWarning',
  success: 'admin.systemSettings.bannerLevelSuccess',
}

const levelLabel = (level: BannerLevel) => t(LEVEL_LABEL_KEYS[level])

function windowLabel(banner: BannerItem): string {
  if (!banner.start_date && !banner.end_date) {
    return t('admin.systemSettings.bannerAlways')
  }
  const bound = (value: string) => (value ? dayjs(value).format('YYYY-MM-DD HH:mm') : '—')
  return `${bound(banner.start_date)} → ${bound(banner.end_date)}`
}

function openEditor(banner?: BannerItem) {
  editingId.value = banner ? banner.id : null
  editing.value = banner ? { ...banner } : createBanner()
  editorVisible.value = true
}

async function saveEditor() {
  const banner = editing.value
  if (!banner) return
  if (!banner.content.trim()) {
    ElMessage.warning(t('admin.systemSettings.bannerContentRequired'))
    return
  }

  const edited = normalizeBanner(banner)
  const next = editingId.value
    ? banners.value.map((item) => (item.id === editingId.value ? edited : item))
    : [...banners.value, edited]

  if (await persistBanners(next)) {
    editorVisible.value = false
    ElMessage.success(t('admin.systemSettings.bannerSaveSuccess'))
  }
}

async function toggleBannerEnabled(banner: BannerItem, enabled: boolean) {
  const next = banners.value.map((item) => (item.id === banner.id ? { ...item, enabled } : item))
  await persistBanners(next)
}

async function confirmRemove(index: number) {
  try {
    await ElMessageBox.confirm(
      t('admin.systemSettings.bannerDeleteConfirm'),
      t('common.delete'),
      {
        type: 'warning',
        confirmButtonText: t('common.confirm'),
        cancelButtonText: t('common.cancel'),
      }
    )
  } catch {
    return
  }

  const next = banners.value.filter((_, position) => position !== index)
  if (await persistBanners(next)) {
    ElMessage.success(t('admin.systemSettings.bannerSaveSuccess'))
  }
}

const festivalEditorVisible = ref(false)
const festivalEditing = ref<FestivalConfig | null>(null)
const festivalEditingId = ref<string | null>(null)

const festivalRange = computed<[string, string] | undefined>({
  get: () => {
    const item = festivalEditing.value
    return item && item.start_date && item.end_date
      ? ([item.start_date, item.end_date] as [string, string])
      : undefined
  },
  set: (value: unknown) => {
    const range = value as [string, string] | null | undefined
    if (festivalEditing.value) {
      festivalEditing.value.start_date = range?.[0] ?? ''
      festivalEditing.value.end_date = range?.[1] ?? ''
    }
  },
})

const FESTIVAL_EFFECT_LABEL_KEYS: Record<FestivalEffect, string> = {
  christmas: 'admin.systemSettings.festivalEffectChristmas',
  spring_festival: 'admin.systemSettings.festivalEffectSpringFestival',
  mid_autumn: 'admin.systemSettings.festivalEffectMidAutumn',
  new_year: 'admin.systemSettings.festivalEffectNewYear',
  custom: 'admin.systemSettings.festivalCustomEffect',
}
const effectLabel = (effect: FestivalEffect) => t(FESTIVAL_EFFECT_LABEL_KEYS[effect])

function festivalWindowLabel(item: FestivalConfig): string {
  return `${item.start_date || '—'} → ${item.end_date || '—'}`
}

function openFestivalEditor(item?: FestivalConfig) {
  festivalEditingId.value = item ? item.id : null
  festivalEditing.value = item
    ? { ...item, custom_colors: [...(item.custom_colors ?? [])] }
    : createFestivalItem()
  festivalEditorVisible.value = true
}

async function saveFestivalEditor() {
  const item = festivalEditing.value
  if (!item) return
  if (item.enabled && (!item.start_date || !item.end_date)) {
    ElMessage.warning(t('admin.systemSettings.festivalWindowRequired'))
    return
  }
  const next = festivalEditingId.value
    ? festivals.value.map((existing) =>
        existing.id === festivalEditingId.value ? { ...item } : existing
      )
    : [...festivals.value, { ...item }]

  if (await persistFestivals(next)) {
    festivalEditorVisible.value = false
    ElMessage.success(t('admin.systemSettings.festivalSaved'))
  }
}

async function toggleFestivalEnabled(row: FestivalConfig, value: boolean) {
  await persistFestivals(
    festivals.value.map((item) => (item.id === row.id ? { ...item, enabled: value } : item))
  )
}

async function confirmFestivalRemove(row: FestivalConfig) {
  try {
    await ElMessageBox.confirm(
      t('admin.systemSettings.festivalRemoveConfirm', {
        name: row.effect === 'custom' && row.custom_name ? row.custom_name : effectLabel(row.effect),
      }),
      t('admin.systemSettings.festivalRemove'),
      { type: 'warning', confirmButtonText: t('common.confirm'), cancelButtonText: t('common.cancel') }
    )
  } catch {
    return
  }
  if (await persistFestivals(festivals.value.filter((item) => item.id !== row.id))) {
    ElMessage.success(t('admin.systemSettings.festivalRemoved'))
  }
}

const previewFestival = (item: FestivalConfig) => {
  window.dispatchEvent(new CustomEvent('festival-preview', { detail: item }))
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

.custom-colors {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  width: 100%;
}

.custom-color-row {
  display: flex;
  align-items: center;
  gap: 2px;
}

.festival-control {
  width: 100%;
  max-width: 420px;
}

.festival-pair {
  display: flex;
  flex-wrap: wrap;
  gap: 0 32px;
}

.festival-pair .el-form-item {
  flex: 1;
  min-width: 340px;
}

.festival-name-cell {
  margin-left: 8px;
  color: var(--el-text-color-regular);
  font-size: 13px;
}

.banner-preview-box {
  display: flex;
  flex-direction: column;
  gap: 6px;
  width: 100%;
  border: 1px dashed var(--el-border-color);
  border-radius: 4px;
  padding: 8px;
  background: var(--el-fill-color-lighter);
}

.banner-toolbar {
  display: flex;
  justify-content: flex-end;
  margin-bottom: 12px;
}

.banner-content-cell {
  display: block;
  max-width: 420px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.banner-window-text {
  font-size: 13px;
  color: var(--el-text-color-regular);
}

.banner-window {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  width: 100%;
}

.banner-window-separator {
  color: var(--el-text-color-secondary);
}

.banner-link-label {
  margin-top: 8px;
}

:deep(.el-switch__label) {
  white-space: nowrap;
}
</style>
