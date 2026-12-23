<template>
  <el-config-provider :locale="elementLocale">
    <div id="app">
      <GlobalProgress />
      <FestivalOverlay />
      <router-view />
      <ServiceUnavailableNotice
        v-if="backendSuspect || backendUnavailable || backendConnectionBlocked"
        :confirmed="backendUnavailable"
        :blocked="backendConnectionBlocked"
      />
      <PWAInstallPrompt />
      <PageAgentLauncher
        v-if="pageAgentInitialized && !pageAgentVisible"
        :visible="pageAgentVisible"
        @toggle="pageAgentToggle"
      />
    </div>
  </el-config-provider>
</template>

<script setup lang="ts">
import { computed, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElConfigProvider } from 'element-plus'
import elementEn from 'element-plus/es/locale/lang/en'
import elementZhCn from 'element-plus/es/locale/lang/zh-cn'
import elementZhTw from 'element-plus/es/locale/lang/zh-tw'
import PWAInstallPrompt from '@/components/common/PWAInstallPrompt.vue'
import PageAgentLauncher from '@/components/common/PageAgentLauncher.vue'
import GlobalProgress from '@/components/common/GlobalProgress.vue'
import FestivalOverlay from '@/components/common/FestivalOverlay.vue'
import ServiceUnavailableNotice from '@/components/common/ServiceUnavailableNotice.vue'
import { useAuthStore } from '@/stores/auth'
import { useIdleSessionHeartbeat } from '@/composables/useIdleSessionHeartbeat'
import { usePageAgent } from '@/composables/usePageAgent'
import {
  backendSuspect,
  backendUnavailable,
  backendConnectionBlocked,
  useBackendReachabilityProbe,
} from '@/composables/useBackendAvailability'

// The reader's chosen language drives Element Plus too, so pagination
// ("Total", "10/page"), date pickers and empty states speak the same language
// as the pages - Element Plus would otherwise fall back to its English copy.
const { locale } = useI18n()
const elementLocale = computed(() => {
  if (locale.value === 'zh-CN') return elementZhCn
  if (locale.value === 'zh-TW') return elementZhTw
  return elementEn
})

// Theme is now managed globally by useTheme composable
// The composable auto-initializes on import

// PageAgent - AI assistant that lives in the webpage
const {
  init: initPageAgent,
  destroy: destroyPageAgent,
  toggle: pageAgentToggle,
  visible: pageAgentVisible,
  initialized: pageAgentInitialized,
} = usePageAgent()
const authStore = useAuthStore()

// A request that cannot reach the server puts a notice over the page - never in
// place of it - and while the answer stays the same the shell keeps asking, which is
// what turns one failed probe into an outage and what ends it again.
useBackendReachabilityProbe()

// Slide the idle session deadline on real user activity (never on background polling)
useIdleSessionHeartbeat()

// Auto-init PageAgent when user logs in, destroy on logout
watch(
  () => authStore.isAuthenticated,
  async (isAuth) => {
    if (isAuth) {
      await initPageAgent()
    } else {
      destroyPageAgent()
    }
  },
  { immediate: true },
)
</script>

<style>
* {
  margin: 0;
  padding: 0;
  box-sizing: border-box;
}

html, body, #app {
  height: 100%;
  font-family: 'Helvetica Neue', Helvetica, 'PingFang SC', 'Hiragino Sans GB',
    'Microsoft YaHei', Arial, sans-serif;
}

/* Light theme secondary text.
   Element's default #909399 measures 3.08:1 on white and 2.77:1 on the page
   background - below AA for the commit ids, timestamps and hints it is used
   for across the app. #676d79 reads at 5.2:1 on white and 4.68:1 on the page
   while staying visibly quieter than regular text. */
:root {
  --el-text-color-secondary: #676d79;
}

/* Dark Theme Support */
[data-theme='dark'] {
  --el-bg-color: #1e293b;
  --el-bg-color-page: #0f172a;
  --el-text-color-primary: #f1f5f9;
  --el-text-color-regular: #cbd5e1;
  --el-text-color-secondary: #94a3b8;
  --el-border-color: #334155;
  --el-border-color-lighter: #475569;
  --el-fill-color: #334155;
  --el-fill-color-light: #1e293b;
  --el-menu-text-color: #cbd5e1;
  /* The accent palette is applied at runtime by `utils/themeColor.ts`, which
     also regenerates every shade derived from it — do not pin a value here. */
  --el-menu-active-color: var(--el-color-primary);
  
  /* Element Plus color variables for dark mode */
  --el-color-success: #67c23a;
  --el-color-warning: #e6a23c;
  --el-color-danger: #f56c6c;
  --el-color-info: #909399;
}

[data-theme='dark'] body {
  background-color: #0f172a;
  color: #f1f5f9;
}

[data-theme='dark'] .el-card {
  background-color: #1e293b;
  border-color: #334155;
}

[data-theme='dark'] .el-descriptions__label,
[data-theme='dark'] .el-descriptions__content {
  border-color: #334155 !important;
}

[data-theme='dark'] .el-table {
  --el-table-bg-color: #1e293b;
  --el-table-tr-bg-color: #1e293b;
  --el-table-header-bg-color: #334155;
  --el-table-row-hover-bg-color: #334155;
  --el-table-border-color: #475569;
}

/* Fix striped table rows in dark mode */
[data-theme='dark'] .el-table--striped .el-table__body tr.el-table__row--striped td.el-table__cell {
  background-color: #263347 !important;
}

[data-theme='dark'] .el-input__wrapper,
[data-theme='dark'] .el-textarea__inner {
  background-color: #334155;
  box-shadow: 0 0 0 1px #475569 inset;
}

[data-theme='dark'] .el-select-dropdown {
  background-color: #1e293b;
  border-color: #334155;
}

[data-theme='dark'] .el-dialog {
  background-color: #1e293b;
}

/* Fix Notification in dark mode */
[data-theme='dark'] .el-notification {
  background-color: #1e293b !important;
  border-color: #334155 !important;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.3) !important;
}

[data-theme='dark'] .el-notification__title {
  color: #f1f5f9 !important;
}

[data-theme='dark'] .el-notification__content {
  color: #cbd5e1 !important;
}

/* Fix Message in dark mode */
[data-theme='dark'] .el-message {
  background-color: #1e293b !important;
  border-color: #334155 !important;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.3) !important;
}

[data-theme='dark'] .el-message__content {
  color: #f1f5f9 !important;
}

/* Fix MessageBox in dark mode */
[data-theme='dark'] .el-message-box {
  background-color: #1e293b !important;
  border-color: #334155 !important;
}

[data-theme='dark'] .el-message-box__title {
  color: #f1f5f9 !important;
}

[data-theme='dark'] .el-message-box__content {
  color: #cbd5e1 !important;
}

/* Fix Menu and Submenu colors in dark mode */
[data-theme='dark'] .el-menu--horizontal > .el-sub-menu .el-sub-menu__title {
  color: #ffffff !important;
}

[data-theme='dark'] .el-menu--horizontal > .el-sub-menu .el-sub-menu__title:hover {
  background-color: rgba(255, 255, 255, 0.1) !important;
}

[data-theme='dark'] .el-menu--popup {
  background-color: #1e293b !important;
  border-color: #334155 !important;
}

[data-theme='dark'] .el-menu--popup .el-menu-item {
  color: #cbd5e1 !important;
  background-color: #1e293b !important;
}

[data-theme='dark'] .el-menu--popup .el-menu-item:hover {
  background-color: #334155 !important;
  color: #f1f5f9 !important;
}

[data-theme='dark'] .el-menu--popup .el-menu-item.is-active {
  color: var(--el-color-primary) !important;
  background-color: rgba(var(--el-color-primary-rgb), 0.1) !important;
}

/* ---- Spacing utilities ----
   The gaps that repeated as inline styles across views: a card that follows
   another section, a toolbar above a table, an icon that trails a label.
   Kept deliberately small - only the steps in actual use, all on a 4px grid,
   so inline `style="margin-top: 20px"` can become a name we can adjust once. */
.u-mt-16 { margin-top: 16px; }
.u-mt-20 { margin-top: 20px; }
.u-mt-24 { margin-top: 24px; }
.u-mb-16 { margin-bottom: 16px; }
.u-mb-20 { margin-bottom: 20px; }
.u-ml-4 { margin-left: 4px; }
.u-ml-8 { margin-left: 8px; }
.u-mr-4 { margin-right: 4px; }
</style>
