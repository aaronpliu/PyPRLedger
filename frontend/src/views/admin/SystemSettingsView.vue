<template>
  <div class="system-settings">
    <div class="settings-header">
      <h2>{{ t('admin.systemSettings.title') }}</h2>
    </div>

    <div class="settings-layout">
      <nav class="settings-nav" :aria-label="t('admin.systemSettings.sectionNavLabel')">
        <button
          v-for="section in sections"
          :key="section.key"
          type="button"
          class="settings-nav-item"
          :class="{ 'settings-nav-item--active': activeSection === section.key }"
          :aria-current="activeSection === section.key ? 'page' : undefined"
          :data-test="`settings-nav-${section.key}`"
          @click="selectSection(section.key)"
        >
          <span class="settings-nav-item__icon">
            <el-icon><component :is="section.icon" /></el-icon>
          </span>
          <span class="settings-nav-item__body">
            <span class="settings-nav-item__text">{{ section.label }}</span>
            <span v-if="section.status" class="settings-nav-item__status">
              <el-tag size="small" :type="section.status.type" effect="plain">
                {{ section.status.text }}
              </el-tag>
            </span>
          </span>
          <span
            v-if="sectionDirty[section.key]"
            class="settings-nav-dot"
            role="status"
            :title="t('admin.systemSettings.unsavedChangesTitle')"
            :aria-label="t('admin.systemSettings.unsavedChangesTitle')"
            :data-test="`settings-nav-dirty-${section.key}`"
          />
        </button>
      </nav>

      <div class="settings-content">
        <GeneralSection v-if="activeSection === 'general'" />
        <LlmSection v-else-if="activeSection === 'llm'" />
        <NotificationSection v-else-if="activeSection === 'notification'" />
        <AppearanceSection v-else-if="activeSection === 'appearance'" />
        <ConfluenceSection v-else-if="activeSection === 'integration'" />
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, provide, ref, watch, type Component } from 'vue'
import { ElMessageBox } from 'element-plus'
import { Bell, Brush, Connection, MagicStick, Setting } from '@element-plus/icons-vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import GeneralSection from './settings/GeneralSection.vue'
import LlmSection from './settings/LlmSection.vue'
import NotificationSection from './settings/NotificationSection.vue'
import AppearanceSection from './settings/AppearanceSection.vue'
import ConfluenceSection from './settings/ConfluenceSection.vue'
import {
  SYSTEM_SETTINGS_KEY,
  SYSTEM_SETTINGS_SECTIONS,
  createSystemSettings,
  type SystemSettingsSection,
} from './settings/useSystemSettings'

interface NavStatus {
  type: 'success' | 'info' | 'warning' | 'danger'
  text: string
}

interface NavSection {
  key: SystemSettingsSection
  label: string
  icon: Component
  status: NavStatus | null
}

const { t } = useI18n()
const route = useRoute()
const router = useRouter()

const context = createSystemSettings()
provide(SYSTEM_SETTINGS_KEY, context)
const {
  settings,
  llmFeatures,
  notificationPreferences,
  confluence,
  activeBannerCount,
  festivalActiveToday,
  sectionDirty,
  discardSectionChanges,
  loadAll,
} = context

function sectionFromQuery(value: unknown): SystemSettingsSection | null {
  const candidate = Array.isArray(value) ? value[0] : value
  return typeof candidate === 'string' &&
    (SYSTEM_SETTINGS_SECTIONS as string[]).includes(candidate)
    ? (candidate as SystemSettingsSection)
    : null
}

const activeSection = ref<SystemSettingsSection>(
  sectionFromQuery(route.query.section) ?? 'general'
)

watch(
  () => route.query.section,
  (value) => {
    activeSection.value = sectionFromQuery(value) ?? 'general'
  }
)

async function selectSection(key: SystemSettingsSection) {
  if (key === activeSection.value) {
    if (route.query.section !== key) {
      await router.replace({ query: { ...route.query, section: key } })
    }
    return
  }

  if (sectionDirty.value[activeSection.value]) {
    try {
      await ElMessageBox.confirm(
        t('admin.systemSettings.unsavedChangesConfirm'),
        t('admin.systemSettings.unsavedChangesTitle'),
        {
          type: 'warning',
          confirmButtonText: t('admin.systemSettings.unsavedChangesLeave'),
          cancelButtonText: t('common.cancel'),
        }
      )
    } catch {
      return
    }
    discardSectionChanges(activeSection.value)
  }

  activeSection.value = key
  await router.replace({ query: { ...route.query, section: key } })
}

const sections = computed<NavSection[]>(() => {
  const featureFlags = Object.values(llmFeatures.value)
  const llmOn = featureFlags.filter((item) => item.effective.enabled).length

  const flags = Object.values(notificationPreferences.value)
  const emailOn = flags.filter((item) => item.email_enabled).length
  const emailStatus: NavStatus | null = flags.length
    ? {
        type: emailOn > 0 ? 'success' : 'info',
        text: t('admin.systemSettings.sectionNotificationStatus', {
          on: emailOn,
          total: flags.length,
        }),
      }
    : null

  const appearanceStatus: NavStatus | null = festivalActiveToday.value
    ? { type: 'success', text: t('admin.systemSettings.festivalActiveToday') }
    : activeBannerCount.value > 0
      ? {
          type: 'info',
          text: t('admin.systemSettings.sectionBannerActive', { count: activeBannerCount.value }),
        }
      : null

  const confluenceStatus: NavStatus = !confluence.value.instance.enabled
    ? { type: 'info', text: t('common.disabled') }
    : confluence.value.instance.has_credentials
      ? { type: 'success', text: t('admin.systemSettings.confluenceCredentialsReady') }
      : { type: 'danger', text: t('admin.systemSettings.confluenceCredentialsMissing') }

  return [
    {
      key: 'general',
      label: t('admin.systemSettings.sectionGeneral'),
      icon: Setting,
      status: settings.value.registration_enabled
        ? { type: 'success', text: t('common.enabled') }
        : { type: 'info', text: t('common.disabled') },
    },
    {
      key: 'llm',
      label: t('admin.systemSettings.sectionAi'),
      icon: MagicStick,
      status:
        llmOn > 0
          ? {
              type: 'success',
              text: t('admin.systemSettings.sectionLlmStatus', {
                on: llmOn,
                total: featureFlags.length,
              }),
            }
          : { type: 'info', text: t('common.disabled') },
    },
    {
      key: 'notification',
      label: t('admin.systemSettings.sectionNotification'),
      icon: Bell,
      status: emailStatus,
    },
    {
      key: 'appearance',
      label: t('admin.systemSettings.sectionAppearance'),
      icon: Brush,
      status: appearanceStatus,
    },
    {
      key: 'integration',
      label: t('admin.systemSettings.sectionIntegration'),
      icon: Connection,
      status: confluenceStatus,
    },
  ]
})

onMounted(async () => {
  await loadAll()
})
</script>

<style scoped>
.system-settings {
  padding: 20px;
}

.settings-header {
  margin-bottom: 16px;
}

.settings-header h2 {
  margin: 0;
  font-size: 20px;
  font-weight: 600;
  color: var(--el-text-color-primary);
}

.settings-layout {
  display: flex;
  align-items: flex-start;
  gap: 24px;
}

.settings-nav {
  position: sticky;
  top: 20px;
  display: flex;
  flex-direction: column;
  gap: 2px;
  flex: 0 0 248px;
  width: 248px;
  padding: 8px;
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 12px;
  background: var(--el-bg-color);
  box-shadow: 0 1px 2px rgba(0, 0, 0, 0.04);
}

.settings-nav-item {
  position: relative;
  display: flex;
  align-items: flex-start;
  gap: 10px;
  width: 100%;
  padding: 10px 12px;
  border: none;
  border-radius: 8px;
  background: transparent;
  color: var(--el-text-color-regular);
  font-size: 14px;
  line-height: 1.35;
  text-align: left;
  cursor: pointer;
  transition: background-color 0.15s ease, color 0.15s ease;
}

.settings-nav-item::before {
  content: '';
  position: absolute;
  left: 0;
  top: 50%;
  width: 3px;
  height: 18px;
  border-radius: 0 3px 3px 0;
  background: var(--el-color-primary);
  transform: translateY(-50%) scaleY(0);
  transition: transform 0.15s ease;
}

.settings-nav-item:hover {
  background: var(--el-fill-color-light);
  color: var(--el-text-color-primary);
}

.settings-nav-item:focus-visible {
  outline: 2px solid var(--el-color-primary);
  outline-offset: 2px;
}

.settings-nav-item--active {
  background: var(--el-color-primary-light-9);
  color: var(--el-color-primary);
  font-weight: 600;
}

.settings-nav-item--active::before {
  transform: translateY(-50%) scaleY(1);
}

.settings-nav-item__icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex: 0 0 26px;
  width: 26px;
  height: 26px;
  margin-top: 1px;
  border-radius: 6px;
  background: var(--el-fill-color-light);
  color: var(--el-text-color-secondary);
  font-size: 15px;
  transition: background-color 0.15s ease, color 0.15s ease;
}

.settings-nav-item:hover .settings-nav-item__icon {
  color: var(--el-text-color-primary);
}

.settings-nav-item--active .settings-nav-item__icon {
  background: var(--el-color-primary-light-8);
  color: var(--el-color-primary);
}

.settings-nav-item__body {
  display: flex;
  flex: 1 1 auto;
  flex-direction: column;
  align-items: flex-start;
  gap: 4px;
  min-width: 0;
  padding-right: 8px;
}

.settings-nav-item__text {
  max-width: 100%;
  white-space: normal;
  overflow-wrap: anywhere;
}

.settings-nav-item__status {
  display: flex;
  max-width: 100%;
}

.settings-nav-item__status .el-tag {
  max-width: 100%;
  height: auto;
  min-height: 20px;
  padding: 1px 8px;
  border-radius: 999px;
  font-weight: 500;
  line-height: 1.4;
}

.settings-nav-item__status :deep(.el-tag__content) {
  white-space: normal;
  overflow-wrap: anywhere;
}

.settings-nav-dot {
  position: absolute;
  top: 12px;
  right: 10px;
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--el-color-warning);
  box-shadow: 0 0 0 3px var(--el-color-warning-light-9);
  flex-shrink: 0;
}

.settings-content {
  flex: 1 1 0;
  min-width: 0;
}

@media (max-width: 900px) {
  .settings-layout {
    flex-direction: column;
    gap: 16px;
  }

  .settings-nav {
    position: static;
    flex-direction: row;
    flex-wrap: nowrap;
    gap: 6px;
    width: 100%;
    flex: none;
    padding: 6px;
    overflow-x: auto;
    scrollbar-width: none;
    -webkit-overflow-scrolling: touch;
  }

  .settings-nav::-webkit-scrollbar {
    display: none;
  }

  .settings-nav-item {
    width: auto;
    flex: 0 0 auto;
    align-items: center;
    padding: 6px 10px;
    gap: 6px;
  }

  .settings-nav-item::before {
    display: none;
  }

  .settings-nav-item__icon {
    flex: 0 0 22px;
    width: 22px;
    height: 22px;
    margin-top: 0;
    font-size: 13px;
  }

  .settings-nav-item__body {
    flex-direction: row;
    align-items: center;
    padding-right: 0;
  }

  .settings-nav-item__text {
    white-space: nowrap;
  }

  .settings-nav-item__status {
    display: none;
  }

  .settings-nav-dot {
    position: static;
  }
}
</style>
