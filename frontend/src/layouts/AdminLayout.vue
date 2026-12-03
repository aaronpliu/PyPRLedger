<template>
  <el-container class="admin-layout">
    <!-- Narrow screens: the sidebar leaves the flow and slides over the page,
         so the content keeps the full width instead of 190px of it -->
    <div
      v-if="isMobile && sidebarOpen"
      class="sidebar-backdrop"
      @click="sidebarOpen = false"
    />

    <!-- Sidebar -->
    <el-aside
      width="200px"
      :class="['admin-sidebar', { 'is-open': sidebarOpen }]"
    >
      <div class="sidebar-header">
        <!-- chrome, not content: a span keeps it out of the heading outline -->
        <span class="sidebar-brand">{{ t('menu.adminPanel') }}</span>
      </div>
      <el-menu
        :default-active="activeMenu"
        router
        background-color="var(--el-bg-color)"
        text-color="var(--el-text-color-regular)"
        active-text-color="var(--el-color-primary)"
        @select="handleMenuSelect"
      >
        <el-menu-item index="/myadmin">
          <el-icon><DataAnalysis /></el-icon>
          <span>{{ t('menu.dashboard') }}</span>
        </el-menu-item>
        <el-menu-item index="/myadmin/system-users">
          <el-icon><User /></el-icon>
          <span>{{ t('menu.systemUsers') }}</span>
        </el-menu-item>
        <el-menu-item index="/myadmin/git-users">
          <el-icon><UserFilled /></el-icon>
          <span>{{ t('menu.gitUsers') }}</span>
        </el-menu-item>
        <el-menu-item index="/myadmin/roles">
          <el-icon><Lock /></el-icon>
          <span>{{ t('menu.roles') }}</span>
        </el-menu-item>
        <el-menu-item index="/myadmin/delegations">
          <el-icon><Share /></el-icon>
          <span>{{ t('menu.delegations') }}</span>
        </el-menu-item>
        <el-menu-item index="/myadmin/audit">
          <el-icon><Document /></el-icon>
          <span>{{ t('menu.auditLogs') }}</span>
        </el-menu-item>
        <el-menu-item index="/myadmin/sessions">
          <el-icon><Monitor /></el-icon>
          <span>{{ t('menu.sessions') }}</span>
        </el-menu-item>
        <el-menu-item index="/myadmin/project-registry">
          <el-icon><Folder /></el-icon>
          <span>{{ t('menu.projectRegistry') }}</span>
        </el-menu-item>
        <el-menu-item index="/myadmin/review-validation">
          <el-icon><TrendCharts /></el-icon>
          <span>{{ t('menu.reviewValidation') }}</span>
        </el-menu-item>
        <el-menu-item index="/myadmin/settings">
          <el-icon><Setting /></el-icon>
          <span>{{ t('menu.systemSettings') }}</span>
        </el-menu-item>
      </el-menu>
    </el-aside>

    <!-- Main content -->
    <el-container>
      <el-header class="admin-header">
        <div class="header-left">
          <el-button
            class="sidebar-toggle"
            text
            :icon="Menu"
            :aria-label="t('menu.adminPanel')"
            :aria-expanded="sidebarOpen"
            @click="sidebarOpen = !sidebarOpen"
          />
        </div>

        <div class="header-right">
          <!-- Global Search -->
          <div class="header-item">
            <GlobalSearch />
          </div>

          <!-- Notification Bell -->
          <div class="header-item">
            <NotificationBell />
          </div>

          <!-- Theme Switcher -->
          <div class="header-item">
            <ThemeSwitcher />
          </div>

          <!-- User Dropdown -->
          <div class="header-item user-dropdown-wrapper">
            <el-dropdown @command="handleCommand">
              <span class="user-info">
                <UserAvatar 
                  :username="authStore.user?.username || ''" 
                  :avatar-url="authStore.user?.avatar_url"
                  :size="32"
                />
                <span class="username-text">{{ authStore.user?.username }}</span>
                <el-icon class="el-icon--right"><ArrowDown /></el-icon>
              </span>
              <template #dropdown>
                <el-dropdown-menu>
                  <el-dropdown-item command="home">{{ t('common.backToHome') }}</el-dropdown-item>
                  <el-dropdown-item command="logout" divided>{{ t('common.logout') }}</el-dropdown-item>
                </el-dropdown-menu>
              </template>
            </el-dropdown>
          </div>
        </div>
      </el-header>

      <el-main class="admin-main">
        <div class="page-wrapper admin-page">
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
  </el-container>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { User, UserFilled, Lock, Share, Document, Monitor, ArrowDown, DataAnalysis, Folder, Setting, TrendCharts, Menu } from '@element-plus/icons-vue'
import { useAuthStore } from '@/stores/auth'
import { useI18n } from 'vue-i18n'
import { ElMessage } from 'element-plus'
import NotificationBell from '@/components/common/NotificationBell.vue'
import GlobalSearch from '@/components/common/GlobalSearch.vue'
import ThemeSwitcher from '@/components/common/ThemeSwitcher.vue'
import UserAvatar from '@/components/user/UserAvatar.vue'
import { UI_VERSION, copyrightNotice, fetchApiVersion } from '@/config/versions'

const { t } = useI18n()
const authStore = useAuthStore()
const router = useRouter()
const route = useRoute()

// API version state
const apiVersion = ref<string>('loading...')

const activeMenu = computed(() => route.path)

// ---- Sidebar drawer on narrow screens ----
// One breakpoint, read from the same media query the CSS uses so the two can
// never disagree about which layout is on screen
const MOBILE_QUERY = '(max-width: 960px)'
const isMobile = ref(false)
const sidebarOpen = ref(false)
let mobileMedia: MediaQueryList | null = null

const syncViewport = (event: MediaQueryList | MediaQueryListEvent) => {
  isMobile.value = event.matches
  // the drawer is a narrow-screen affordance only: leaving the breakpoint
  // closes it so the desktop layout never inherits an open overlay
  if (!event.matches) sidebarOpen.value = false
}

onMounted(async () => {
  apiVersion.value = await fetchApiVersion()
  mobileMedia = window.matchMedia(MOBILE_QUERY)
  syncViewport(mobileMedia)
  mobileMedia.addEventListener('change', syncViewport)
})

onBeforeUnmount(() => {
  mobileMedia?.removeEventListener('change', syncViewport)
})

// navigating away from the page the drawer was opened on closes it
watch(() => route.path, () => {
  sidebarOpen.value = false
})

const handleMenuSelect = () => {
  if (isMobile.value) sidebarOpen.value = false
}

const handleCommand = (command: string) => {
  if (command === 'logout') {
    authStore.logout()
    ElMessage.success('Logged out successfully')
  } else if (command === 'home') {
    router.push('/')
  }
}
</script>

<style scoped>
.admin-layout {
  /* vh for old engines, dvh for mobile browsers whose chrome shrinks the
     visual viewport */
  height: 100vh;
  height: 100dvh;
}

/* the hamburger only exists where the sidebar becomes a drawer */
.header-left {
  display: none;
}

.sidebar-toggle {
  margin-left: -8px;
}

.sidebar-backdrop {
  position: fixed;
  inset: 0;
  z-index: 1000;
  background: rgba(0, 0, 0, 0.38);
}

.admin-sidebar {
  background: var(--el-bg-color);
  overflow-y: auto;
}

/* exactly the height of .admin-header, so the two top borders and the first
   menu item line up with the content column instead of drifting a few px */
.sidebar-header {
  height: 60px;
  padding: 0 20px;
  display: flex;
  align-items: center;
  flex-shrink: 0;
  color: var(--el-text-color-primary);
  border-bottom: 1px solid var(--el-border-color-lighter);
}

.sidebar-brand {
  margin: 0;
  font-size: 18px;
  font-weight: 600;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.admin-header {
  background: var(--el-bg-color);
  border-bottom: 1px solid var(--el-border-color-lighter);
  display: flex;
  justify-content: flex-end;
  align-items: center;
  padding: 0 24px;
  height: 60px;
}

.header-right {
  display: flex;
  align-items: center;
  gap: 16px;
}

.header-item {
  display: flex;
  align-items: center;
}

.user-dropdown-wrapper {
  margin-left: 8px;
}

.user-info {
  cursor: pointer;
  display: flex;
  align-items: center;
  gap: 8px;
  color: var(--el-text-color-primary);
  padding: 6px 12px;
  border-radius: 8px;
  transition: background-color 0.2s;
  font-weight: 500;
}

.user-info:hover {
  background-color: var(--el-fill-color-light);
}

.username-text {
  max-width: 120px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.admin-main {
  background: var(--el-bg-color-page);
  padding: 20px;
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

/* ---- Narrow screens ----
   Below 960px the sidebar leaves the flow: fixed 200px panel that slides in
   over the page, opened from the header. The content keeps the whole width,
   which is what the tables need. */
@media (max-width: 960px) {
  .header-left {
    display: flex;
    align-items: center;
  }

  .admin-sidebar {
    position: fixed;
    top: 0;
    bottom: 0;
    left: 0;
    z-index: 1001;
    transform: translateX(-100%);
    transition: transform 0.25s ease;
    box-shadow: 4px 0 16px rgba(0, 0, 0, 0.18);
  }

  .admin-sidebar.is-open {
    transform: translateX(0);
  }

  .admin-main {
    padding: 16px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .admin-sidebar {
    transition: none;
  }
}
</style>
