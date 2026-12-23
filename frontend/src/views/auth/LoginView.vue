<template>
  <AuthSplitLayout>
    <!-- Login Card -->
    <el-card class="auth-card" shadow="always">
      <div class="card-header">
        <BrandLogo variant="mark" :height="46" chip alt="" class="brand-mark" />
        <div class="card-header-text">
          <h2 class="card-title">{{ t('auth.login_title') }}</h2>
          <p class="card-subtitle">{{ t('auth.login_subtitle') }}</p>
        </div>
      </div>
        
        <el-form
          :model="form"
          :rules="rules"
          ref="formRef"
          label-width="0"
          class="auth-form"
          @submit.prevent="handleLogin"
        >
          <el-form-item prop="username">
            <!-- A visible label, not a placeholder: the field keeps saying what
                 it is after the user starts typing, and a screen reader has
                 something to announce. The placeholder is an example only. -->
            <label class="field-label" for="login-username">{{ t('auth.username') }}</label>
            <el-input
              id="login-username"
              v-model="form.username"
              name="username"
              autocomplete="username"
              autocapitalize="none"
              spellcheck="false"
              :placeholder="t('auth.username_placeholder')"
              size="large"
              clearable
              :disabled="loading"
            >
              <template #prefix>
                <el-icon><User /></el-icon>
              </template>
            </el-input>
          </el-form-item>

          <el-form-item prop="password">
            <label class="field-label" for="login-password">{{ t('auth.password') }}</label>
            <el-input
              id="login-password"
              v-model="form.password"
              name="password"
              type="password"
              autocomplete="current-password"
              :placeholder="t('auth.password_placeholder')"
              size="large"
              show-password
              :disabled="loading"
            >
              <template #prefix>
                <el-icon><Lock /></el-icon>
              </template>
            </el-input>
          </el-form-item>

          <!-- The message sits above the button: the eye is on the button
               after a failed attempt, and an alert inserted below it pushed
               the footer down while the reader was looking elsewhere -->
          <div class="error-slot" role="alert" aria-live="assertive">
            <el-alert
              v-if="connectionBlocked"
              :title="t('errors.connection_blocked')"
              type="error"
              :closable="true"
              @close="connectionBlocked = false"
              show-icon
              class="inline-error"
            >
              <template #default>
                <div class="blocked-error__body">
                  <span>{{ t('errors.connection_blocked_hint') }}</span>
                  <el-button size="small" type="primary" @click="reloadPage">
                    {{ t('errors.reload_page') }}
                  </el-button>
                </div>
              </template>
            </el-alert>
            <el-alert
              v-else-if="loginError"
              :title="loginError"
              type="error"
              :closable="true"
              @close="loginError = ''"
              show-icon
              class="inline-error"
            />
          </div>

          <el-form-item>
            <!-- native-type submit: Enter works from either field, and the
                 password manager sees a real sign-in form -->
            <el-button
              type="primary"
              size="large"
              native-type="submit"
              :loading="loading"
              class="submit-button"
            >
              {{ loading ? t('common.logging_in') : t('common.login') }}
            </el-button>
          </el-form-item>

          <p class="auth-hint">{{ t('auth.forgot_password') }}</p>

          <div class="auth-footer" v-if="registrationEnabled">
            <span>{{ t('auth.dont_have_account') }}</span>
            <router-link to="/register" class="auth-link">{{ t('common.register') }}</router-link>
          </div>
        </el-form>
      </el-card>
</AuthSplitLayout>
</template>

<script setup lang="ts">
import { ref, reactive, computed, watch, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { ElMessage } from 'element-plus'
import type { FormInstance, FormRules } from 'element-plus'
import { User, Lock } from '@element-plus/icons-vue'
import { rbacApi } from '@/api/rbac'
import { confirmBackendDown, isNetworkFailure } from '@/composables/useBackendAvailability'
import { useI18n } from 'vue-i18n'
import AuthSplitLayout from '@/components/auth/AuthSplitLayout.vue'
import BrandLogo from '@/components/common/BrandLogo.vue'

const router = useRouter()
const authStore = useAuthStore()
const { t, locale } = useI18n()

const formRef = ref<FormInstance>()
const loading = ref(false)
const registrationEnabled = ref(false)
const loginError = ref('')
const connectionBlocked = ref(false)

function reloadPage() {
  window.location.reload()
}

// Check if registration is enabled
onMounted(async () => {
  try {
    const response = await rbacApi.getRegistrationEnabled()
    registrationEnabled.value = response.registration_enabled
  } catch (error) {
    console.error('Failed to check registration status:', error)
    // Default to disabled on error for security
    registrationEnabled.value = false
  }
})

const form = reactive({
  username: '',
  password: '',
})

// Computed so validation messages follow a language change made on this page
// Only presence is checked here: length is a rule for setting a password, and
// an account created before the policy was tightened must still be able to sign
// in with the password it has
const rules = computed<FormRules>(() => ({
  username: [
    { required: true, message: t('auth.username_required'), trigger: 'blur' },
  ],
  password: [
    { required: true, message: t('auth.password_required'), trigger: 'blur' },
  ],
}))

// A message already on screen was written in the previous language
watch(locale, () => {
  loginError.value = ''
  connectionBlocked.value = false
  formRef.value?.clearValidate()
})

const handleLogin = async () => {
  if (!formRef.value) return

  // Clear previous errors
  loginError.value = ''
  connectionBlocked.value = false

  await formRef.value.validate(async (valid) => {
    if (valid) {
      loading.value = true
      try {
        await authStore.login(form)
        router.push('/')
      } catch (error: any) {
        console.error('Login error:', error)

        // No HTTP answer means the browser refused the connection (an untrusted
        // or self-signed certificate is common on the intranet). Showing
        // "Network Error" or "login failed" sends the reader down the wrong path;
        // the recovery is to trust the certificate and reload the page.
        if (isNetworkFailure(error)) {
          void confirmBackendDown()
          connectionBlocked.value = true
          return
        }

        // Extract specific error message from the response
        // Backend returns: { error: "CODE", message: "Human readable message", detail: null }
        const responseData = error?.response?.data
        loginError.value = responseData?.message ||
                         responseData?.detail ||
                         responseData?.error ||
                         error?.message ||
                         t('auth.login_failed')

        console.log('Extracted error message:', loginError.value)
      } finally {
        loading.value = false
      }
    }
  })
}

</script>

<style scoped>
/* The page's own styles start at the card: the container, the brand header and
   the switchers live in the shared split layout now */

/* Auth Card */
.auth-card {
  width: 100%;
  border-radius: 16px;
  background: var(--el-bg-color-overlay);
  border: 1px solid var(--el-border-color-lighter);
  box-shadow:
    0 1px 2px rgba(15, 23, 42, 0.04),
    0 12px 32px -12px rgba(15, 23, 42, 0.14);
}

[data-theme='dark'] .auth-card {
  box-shadow:
    0 1px 2px rgba(0, 0, 0, 0.35),
    0 12px 36px -10px rgba(0, 0, 0, 0.5);
}

.auth-card :deep(.el-card__body) {
  padding: 32px 28px;
}

.card-header {
  display: flex;
  align-items: center;
  gap: 16px;
  margin-bottom: 24px;
}

/* The mark in its tile, the words beside it: one line, vertically centred */
.card-header-text {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

/* The system mark, in its white tile, ties the form to the brand panel */
.brand-mark {
  flex-shrink: 0;
}

.card-title {
  font-size: 1.4rem;
  font-weight: 700;
  color: var(--el-text-color-primary);
  margin: 0;
  letter-spacing: -0.01em;
}

.card-subtitle {
  font-size: 0.9rem;
  /* regular, not secondary: #909399 on white measures 3.08:1, below AA */
  color: var(--el-text-color-regular);
  margin: 0;
  line-height: 1.5;
}

/* ---- Contrast-safe accent ----
   The brand primary (#409eff by default, user-changeable) only reaches
   2.78:1 against white text, and 2.78:1 as link text on the card. Mixing it
   with black keeps the hue while crossing AA 4.5:1 - and because the mix is
   computed from the token, a custom accent stays legible too. */
.auth-card {
  --auth-accent-strong: color-mix(in srgb, var(--el-color-primary) 72%, #000);
  --auth-accent-stronger: color-mix(in srgb, var(--el-color-primary) 62%, #000);
}

/* Form Styles */
.auth-form {
  width: 100%;
}

.auth-form :deep(.el-form-item) {
  margin-bottom: 16px;
}

/* the label sits above its field, so the form item stacks instead of using
   Element's horizontal label column (label-width is 0 here) */
.auth-form :deep(.el-form-item__content) {
  flex-direction: column;
  align-items: stretch;
}

.field-label {
  display: block;
  margin-bottom: 8px;
  font-size: 0.8rem;
  font-weight: 600;
  letter-spacing: 0.01em;
  line-height: 1.4;
  /* 6:1 on the card, where the secondary grey only reached 3.08 */
  color: var(--el-text-color-regular);
  cursor: pointer;
}

.auth-form :deep(.el-input__wrapper) {
  border-radius: 10px;
  padding: 12px 16px;
  background: transparent;
  border: 1.5px solid var(--el-border-color);
  box-shadow: none;
  transition: border-color 0.2s ease, box-shadow 0.2s ease;
}

.auth-form :deep(.el-input__wrapper:hover) {
  border-color: var(--el-border-color-hover);
}

.auth-form :deep(.el-input__wrapper.is-focus) {
  border-color: var(--el-color-primary);
  box-shadow: 0 0 0 3px color-mix(in srgb, var(--el-color-primary) 14%, transparent);
}

.auth-form :deep(.el-input__inner) {
  color: var(--el-text-color-primary);
  font-size: 0.95rem;
}

.auth-form :deep(.el-input__prefix) {
  color: var(--el-text-color-secondary);
  margin-right: 8px;
  transition: color 0.2s ease;
}

/* the field tells you it is listening: its icon joins the focus colour */
.auth-form :deep(.el-input__wrapper.is-focus .el-input__prefix) {
  color: var(--el-color-primary);
}

.submit-button {
  width: 100%;
  height: 48px;
  border-radius: 10px;
  font-size: 0.95rem;
  font-weight: 600;
  letter-spacing: 0.01em;
  /* white on the strong mix reads at ~5:1; the plain token only reached 2.78 */
  background: var(--auth-accent-strong);
  border: 1px solid var(--auth-accent-strong);
  color: #ffffff;
  transition: background-color 0.2s ease, box-shadow 0.2s ease;
  margin-top: 8px;
}

/* hover deepens instead of lightening: a lighter fill would drop the label
   under AA, which is where the old default went wrong */
.submit-button:hover,
.submit-button:focus {
  background: var(--auth-accent-stronger);
  border-color: var(--auth-accent-stronger);
  color: #ffffff;
  box-shadow: 0 4px 14px color-mix(in srgb, var(--el-color-primary) 28%, transparent);
}

/* Inline Error Message */
.error-slot {
  /* the slot itself is invisible: it only exists so assistive tech has a
     live region to announce into before anything is in it */
  display: block;
}

.inline-error {
  margin: 0 0 16px;
  border-radius: 8px;
  animation: slideDown 0.3s ease;
}

.blocked-error__body {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 8px;
  line-height: 1.5;
}

@keyframes slideDown {
  from {
    opacity: 0;
    transform: translateY(-10px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

.submit-button:active {
  transform: translateY(0);
}

/* The only way back in for a forgotten password: stated plainly, since the
   page can do nothing about it by itself */
.auth-hint {
  margin: 4px 0 0;
  text-align: center;
  font-size: 0.8rem;
  line-height: 1.5;
  /* regular, not secondary: the hint is instruction text, not decoration */
  color: var(--el-text-color-regular);
}

/* Footer */
.auth-footer {
  text-align: center;
  margin-top: 16px;
  padding-top: 16px;
  border-top: 1px solid var(--el-border-color-lighter);
  color: var(--el-text-color-regular);
  font-size: 0.9rem;
}

.auth-link {
  color: var(--auth-accent-strong);
  text-decoration: none;
  font-weight: 600;
  margin-left: 4px;
  transition: color 0.2s ease;
}

.auth-link:hover {
  color: var(--auth-accent-stronger);
  text-decoration: underline;
}

/* Stacked, the panel behind the card already carries the theme surface, so the
   card drops its shadow and sits flat instead of nesting frames in frames */
@media (max-width: 960px) {
  .auth-card {
    box-shadow: none;
  }
}

@media (max-width: 768px) {
  .card-title {
    font-size: 1.3rem;
  }
}

@media (max-width: 480px) {
  .auth-card :deep(.el-card__body) {
    padding: 24px 20px;
  }

  .card-title {
    font-size: 1.2rem;
  }
}
</style>
