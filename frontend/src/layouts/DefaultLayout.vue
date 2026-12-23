<template>
  <el-container class="layout-container">
    <!-- Header -->
    <el-header class="layout-header" role="banner">
      <div class="header-content">
        <div class="header-left">
          <h1 class="logo" role="heading" aria-level="1">
            <BrandLogo variant="mark" :height="30" chip alt="" />
            <span>PR Ledger</span>
          </h1>
          <nav role="navigation" aria-label="Main navigation">
            <el-menu
              mode="horizontal"
              :default-active="activeMenu"
              :ellipsis="false"
              router
              background-color="var(--el-color-primary)"
              text-color="#ffffff"
              active-text-color="#ffd04b"
              style="border: none"
              aria-label="Main menu"
            >
              <!-- One entry, two readings: the personal dashboard and the
                   repository-scoped one are the same kind of page - a summary
                   you read, not a workflow you work in - so they share a menu. -->
              <el-sub-menu index="/overview">
                <template #title>{{ t('menu.overview') }}</template>
                <el-menu-item index="/">{{ t('menu.myDashboard') }}</el-menu-item>
                <el-menu-item index="/insights/repository">{{ t('menu.repositoryInsights') }}</el-menu-item>
              </el-sub-menu>
              <el-menu-item index="/reviews">{{ t('menu.reviews') }}</el-menu-item>
              <el-sub-menu v-if="isAdmin" index="/task-assignment">
                <template #title>{{ t('menu.taskAssignment') }}</template>
                <!-- Applications sub-group -->
                <el-sub-menu index="/applications" popper-class="applications-menu-popper">
                  <template #title>{{ t('menu.applications') }}</template>
                  <el-menu-item index="/task-assignment">{{ t('menu.allTasks') }}</el-menu-item>
                  <el-menu-item
                    v-for="app in apps"
                    :key="app.app_name"
                    :index="`/task-assignment/app/${encodeURIComponent(app.app_name)}`"
                  >
                    {{ app.app_name }}
                  </el-menu-item>
                </el-sub-menu>
                <el-menu-item index="/task-assignment/rules">{{ t('menu.autoRules') }}</el-menu-item>
                <el-menu-item index="/task-assignment/analytics">{{ t('menu.analytics') }}</el-menu-item>
              </el-sub-menu>
              <el-sub-menu index="/scores">
                <template #title>{{ t('menu.scores') }}</template>
                <el-menu-item index="/scores">{{ t('menu.scoreList') }}</el-menu-item>
                <el-menu-item index="/scores/analytics">{{ t('menu.analytics') }}</el-menu-item>
              </el-sub-menu>
              <!-- Standalone release tooling - independent of the review workflow -->
              <el-sub-menu index="/releases">
                <template #title>{{ t('menu.releases') }}</template>
                <el-menu-item index="/releases">{{ t('menu.releaseComparison') }}</el-menu-item>
                <el-menu-item index="/releases/notes">{{ t('menu.releaseNotes') }}</el-menu-item>
                <el-menu-item index="/releases/dependency-graph">{{ t('menu.releaseDependencyGraph') }}</el-menu-item>
                <el-menu-item index="/releases/apps">{{ t('menu.appDiff') }}</el-menu-item>
              </el-sub-menu>
              <el-menu-item index="/notifications">{{ t('menu.notifications') }}</el-menu-item>
            </el-menu>
          </nav>
        </div>
        <div class="header-actions" role="toolbar" aria-label="User actions">
          <!-- Global Search -->
          <GlobalSearch />

          <!-- Notification Bell -->
          <NotificationBell />

          <!-- Language Switcher -->
          <LanguageSwitcher />

          <!-- Theme Switcher -->
          <ThemeSwitcher />

          <!-- User Menu -->
          <el-dropdown @command="handleCommand">
            <span class="user-info" role="button" tabindex="0" :aria-label="`User menu for ${authStore.user?.username}`">
              <UserAvatar 
                v-if="authStore.user" 
                :username="authStore.user.username"
                :avatar-url="authStore.user.avatar_url"
                :size="32"
              />
              <span class="username-text">{{ authStore.user?.username }}</span>
              <el-icon class="el-icon--right"><ArrowDown /></el-icon>
            </span>
            <template #dropdown>
              <el-dropdown-menu role="menu" aria-label="User options">
                <el-dropdown-item command="profile" role="menuitem">{{ t('common.profile') }}</el-dropdown-item>
                <el-dropdown-item v-if="isSystemAdmin" command="admin" role="menuitem">
                  <el-icon><Lock /></el-icon>
                  {{ t('menu.adminPanel') }}
                </el-dropdown-item>
                <el-dropdown-item command="logout" divided role="menuitem">{{ t('common.logout') }}</el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </div>
    </el-header>

    <!-- Main content -->
    <el-main class="layout-main" role="main">
      <ReviewsBanner v-if="isReviewsPage" />
      <div class="page-wrapper">
        <router-view />
        
        <!-- Page-level version info (shown at bottom of each page) -->
        <div class="page-version-info">
          <span class="copyright">{{ copyrightNotice() }}</span>
          <span class="version-separator">|</span>
          <span class="version-info">
            UI v{{ UI_VERSION }} | API v{{ apiVersion }}
          </span>
        </div>
      </div>
    </el-main>
  </el-container>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { ArrowDown, Lock } from '@element-plus/icons-vue'
import { useAuthStore } from '@/stores/auth'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { useI18n } from 'vue-i18n'
import { useKeyboardShortcuts } from '@/composables/useKeyboardShortcuts'
import BrandLogo from '@/components/common/BrandLogo.vue'
import NotificationBell from '@/components/common/NotificationBell.vue'
import GlobalSearch from '@/components/common/GlobalSearch.vue'
import ThemeSwitcher from '@/components/common/ThemeSwitcher.vue'
import LanguageSwitcher from '@/components/common/LanguageSwitcher.vue'
import UserAvatar from '@/components/user/UserAvatar.vue'
import ReviewsBanner from '@/components/common/ReviewsBanner.vue'
import { UI_VERSION, copyrightNotice, fetchApiVersion, getApiVersion } from '@/config/versions'
import { projectRegistryApi, type AppInfo } from '@/api/projectRegistry'

const authStore = useAuthStore()
const router = useRouter()
const route = useRoute()
const { t } = useI18n()

// API version state
const apiVersion = ref<string>('loading...')

// Check if current page is Reviews page
const isReviewsPage = computed(() => route.path.startsWith('/reviews'))

// App names for menu
const apps = ref<AppInfo[]>([])

// Fetch API version on mount
onMounted(async () => {
  apiVersion.value = await fetchApiVersion()
})

// Initialize keyboard shortcuts
useKeyboardShortcuts()

onMounted(() => {
  // Show shortcut hint on first visit
  if (!localStorage.getItem('shortcuts_hint_shown')) {
    setTimeout(() => {
      ElMessage({
        message: t('shortcuts.hint'),
        type: 'info',
        duration: 3000,
      })
      localStorage.setItem('shortcuts_hint_shown', 'true')
    }, 2000)
  }
})

// Load app names for menu
onMounted(async () => {
  try {
    apps.value = await projectRegistryApi.listApps()
  } catch (e) {
    console.error('Failed to load app names for menu:', e)
  }
})

const activeMenu = computed(() => route.path)

// Check if user is admin (review_admin or system_admin)
const isAdmin = computed(() => {
  const userRoles = authStore.user?.roles || []
  return userRoles.includes('review_admin') || userRoles.includes('system_admin')
})

// Check if user is system_admin (only for accessing /myadmin)
const isSystemAdmin = computed(() => {
  const userRoles = authStore.user?.roles || []
  return userRoles.includes('system_admin')
})

const handleCommand = (command: string) => {
  if (command === 'logout') {
    authStore.logout()
    ElMessage.success(t('auth.logout_success'))
  } else if (command === 'profile') {
    router.push('/profile')
  } else if (command === 'admin') {
    router.push('/myadmin')
  }
}

</script>

<style scoped>
.layout-container {
  height: 100vh;
}

.layout-header {
  background: var(--el-color-primary);
  color: white;
  padding: 0 20px;
}

.header-content {
  display: flex;
  justify-content: space-between;
  align-items: center;
  height: 100%;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 20px;
  flex: 1 1 auto;
  min-width: 0;
}

.logo {
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 20px;
  font-weight: bold;
  flex: 0 0 auto;
  white-space: nowrap;
  margin: 0;
}

/* Every menu item stays visible: the menu never collapses into "..." and scrolls
   horizontally instead when the window is too narrow for all entries. */
.header-left :deep(nav) {
  flex: 1 1 auto;
  min-width: 0;
  overflow-x: auto;
  overflow-y: hidden;
  scrollbar-width: thin;
}

.header-left :deep(nav)::-webkit-scrollbar {
  height: 4px;
}

.header-left :deep(nav)::-webkit-scrollbar-thumb {
  background: rgba(255, 255, 255, 0.35);
  border-radius: 2px;
}

.header-left :deep(nav)::-webkit-scrollbar-track {
  background: transparent;
}

.header-left :deep(.el-menu--horizontal) {
  border-bottom: none;
  white-space: nowrap;
}

/* The applications popup is teleported to body. Cap it by the space actually
   available below the header so it scrolls only when the list cannot fit. */
:global(.applications-menu-popper .el-menu--popup) {
  max-height: calc(100vh - var(--el-menu-horizontal-height, 60px) - 20px);
  overflow-y: auto;
  overscroll-behavior: contain;
  scrollbar-width: thin;
}

:global(.applications-menu-popper .el-menu--popup::-webkit-scrollbar) {
  width: 6px;
}

:global(.applications-menu-popper .el-menu--popup::-webkit-scrollbar-thumb) {
  background: var(--el-border-color);
  border-radius: 3px;
}

:global(.applications-menu-popper .el-menu--popup::-webkit-scrollbar-track) {
  background: transparent;
}

.header-actions {
  display: flex;
  align-items: center;
  gap: 16px;
  flex: 0 0 auto;
}

.user-info {
  display: flex;
  align-items: center;
  gap: 8px;
  cursor: pointer;
  color: white;
}

.username-text {
  margin-left: 4px;
}

.user-info:hover {
  opacity: 0.8;
}

.layout-main {
  padding: 20px;
  background: var(--el-bg-color-page);
  display: flex;
  flex-direction: column;
  min-height: calc(100vh - 60px); /* Subtract header height */
}

.page-wrapper {
  display: flex;
  flex-direction: column;
  flex: 1;
  min-height: 0;
}

.page-version-info {
  margin-top: auto; /* Push to bottom of flex container */
  padding: 20px 0;
  text-align: center;
  font-size: 12px;
  color: var(--el-text-color-secondary);
  opacity: 0.7;
  flex-shrink: 0; /* Prevent footer from shrinking */
}

.copyright {
  font-weight: 500;
}

.version-separator {
  margin: 0 8px;
  opacity: 0.5;
}

.version-info {
  font-family: monospace;
}
</style>
