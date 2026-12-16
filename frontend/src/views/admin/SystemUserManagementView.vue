<template>
  <div class="user-management">
    <el-card>
      <template #header>
        <div class="card-header">
          <h1>{{ t('admin.user_management') }}</h1>
          <el-button type="primary" @click="showCreateDialog = true">
            <el-icon><Plus /></el-icon>
            Add User
          </el-button>
        </div>
      </template>

      <!-- Search and Filters -->
      <el-form :inline="true" class="filter-form">
        <el-form-item :label="t('common.search')">
          <el-input
            v-model="searchQuery"
            :placeholder="t('admin.systemUserPage.search_placeholder')"
            clearable
            style="width: 300px"
            @clear="handleSearchClear"
            @keyup.enter="loadUsers"
          >
            <template #append>
              <el-button @click="loadUsers">
                <el-icon><Search /></el-icon>
              </el-button>
            </template>
          </el-input>
        </el-form-item>
        
        <el-form-item :label="t('admin.systemUserPage.status')">
          <el-select v-model="statusFilter" :placeholder="t('admin.systemUserPage.all_status')" clearable style="width: 150px" @change="loadUsers">
            <el-option :label="t('admin.systemUserPage.active')" :value="true" />
            <el-option :label="t('admin.systemUserPage.inactive')" :value="false" />
          </el-select>
        </el-form-item>
      </el-form>

      <!-- Users Table -->
      <el-table :data="users" v-loading="loading" stripe>
        <el-table-column prop="id" label="ID" width="80" />
        <el-table-column :label="t('admin.systemUserPage.avatar')" width="80">
          <template #default="{ row }">
            <UserAvatar 
              :username="row.username" 
              :avatar-url="row.avatar_url"
              :size="40"
            />
          </template>
        </el-table-column>
        <el-table-column prop="username" :label="t('admin.systemUserPage.username')" width="150" />
        <el-table-column prop="email" :label="t('admin.systemUserPage.email')" min-width="200" />
        <el-table-column :label="t('admin.systemUserPage.roles')" min-width="180">
          <template #default="{ row }">
            <div style="display: flex; align-items: center; gap: 4px; flex-wrap: wrap;">
              <el-tag 
                v-if="row.roles && row.roles.length > 0"
                v-for="role in row.roles.slice(0, 2)" 
                :key="role"
                size="small"
              >
                {{ role }}
              </el-tag>
              <span v-else class="text-muted">{{ t('admin.systemUserPage.no_role') }}</span>
              <el-tag 
                v-if="row.roles && row.roles.length > 2"
                size="small"
                type="info"
              >
                +{{ row.roles.length - 2 }}
              </el-tag>
              
              <!-- Delegated Role Badge -->
              <el-tooltip 
                v-if="hasDelegatedRole(row.id)"
                content="Has delegated role(s)"
                placement="top"
              >
                <el-tag size="small" type="warning" effect="plain">
                  <el-icon><Share /></el-icon>
                  Delegated
                </el-tag>
              </el-tooltip>
            </div>
          </template>
        </el-table-column>
        <el-table-column prop="is_active" :label="t('admin.systemUserPage.status')" width="120">
          <template #default="{ row }">
            <el-tag :type="row.is_active ? 'success' : 'danger'">
              {{ row.is_active ? t('admin.systemUserPage.active') : t('admin.systemUserPage.inactive') }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="last_login_at" :label="t('admin.systemUserPage.last_login')" width="180">
          <template #default="{ row }">
            {{ row.last_login_at ? formatDate(row.last_login_at) : t('admin.systemUserPage.never') }}
          </template>
        </el-table-column>
        <el-table-column prop="created_at" :label="t('common.created')" width="180">
          <template #default="{ row }">
            {{ formatDate(row.created_at) }}
          </template>
        </el-table-column>

        <el-table-column :label="t('common.actions')" width="160" fixed="right">
          <template #default="{ row }">
            <div class="action-btns">
              <el-button size="small" type="primary" @click="viewRoles(row)">
                <el-icon><Key /></el-icon>
                Roles
              </el-button>
              <el-dropdown trigger="click" @command="(command: string) => handleAction(command, row)">
                <el-button size="small" :icon="MoreFilled" :title="t('common.more')" :aria-label="t('admin.more_actions', 'More actions')" />
                <template #dropdown>
                  <el-dropdown-menu>
                    <el-dropdown-item :command="'projects'">{{ t('admin.systemUserPage.projects') }}</el-dropdown-item>
                    <el-dropdown-item :command="'toggle'">
                      {{ row.is_active ? t('admin.systemUserPage.deactivate') : t('admin.systemUserPage.activate') }}
                    </el-dropdown-item>
                    <el-dropdown-item :command="'reset'" divided>
                      {{ t('admin.systemUserPage.reset_password') }}
                    </el-dropdown-item>
                    <el-dropdown-item :command="'delete'" divided style="color: #f56c6c;">
                      <el-icon><Delete /></el-icon> {{ t('common.delete') }}
                    </el-dropdown-item>
                  </el-dropdown-menu>
                </template>
              </el-dropdown>
            </div>
          </template>
        </el-table-column>
      </el-table>

      <!-- Pagination -->
      <div class="pagination-container">
        <el-pagination
          v-model:current-page="currentPage"
          v-model:page-size="pageSize"
          :total="total"
          :page-sizes="[10, 20, 50, 100]"
          layout="total, sizes, prev, pager, next, jumper"
          @size-change="loadUsers"
          @current-change="loadUsers"
        />
      </div>
    </el-card>

    <!-- Create User Dialog -->
    <el-dialog v-model="showCreateDialog" :title="t('admin.systemUserPage.add_title')" width="600px">
      <el-form :model="createForm" :rules="createRules" ref="createFormRef" label-width="140px" class="user-form">
        <el-form-item :label="t('admin.systemUserPage.username')" prop="username">
          <el-input v-model="createForm.username" :placeholder="t('admin.systemUserPage.enter_username')" />
        </el-form-item>
        
        <el-form-item :label="t('admin.systemUserPage.email')" prop="email">
          <el-input v-model="createForm.email" :placeholder="t('admin.systemUserPage.enter_email')" />
        </el-form-item>
        
        <el-form-item :label="t('admin.systemUserPage.password')" prop="password">
          <el-input v-model="createForm.password" type="password" :placeholder="t('admin.systemUserPage.enter_password')" show-password />
          <PasswordRuleHints :password="createForm.password" />
        </el-form-item>
        
        <el-form-item :label="t('admin.systemUserPage.confirm_password')" prop="confirmPassword">
          <el-input v-model="createForm.confirmPassword" type="password" :placeholder="t('admin.systemUserPage.confirm_password_placeholder')" show-password />
        </el-form-item>
      </el-form>
      
      <template #footer>
        <span class="dialog-footer">
          <el-button @click="showCreateDialog = false">{{ t('common.cancel') }}</el-button>
          <el-button type="primary" :loading="creating" :disabled="!createPasswordValid" @click="handleCreate">
            Create User
          </el-button>
        </span>
      </template>
    </el-dialog>

    <!-- Role Management Dialog -->
    <el-dialog v-model="showRoleDialog" :title="t('admin.systemUserPage.role_dialog_title')" width="700px">
      <div v-if="selectedUser">
        <h4>User: {{ selectedUser.username }}</h4>
        
        <!-- Current Roles -->
        <h5 style="margin-top: 16px;">Current Roles:</h5>
        <el-table :data="currentRoles" size="small" border>
          <el-table-column prop="role_name" :label="t('admin.systemUserPage.role')" width="150" />
          <el-table-column :label="t('common.actions')" width="100">
            <template #default="{ row }">
              <el-tooltip
                v-if="isProtectedRole(row)"
                content="The system_admin role cannot be revoked"
                placement="top"
              >
                <el-button size="small" type="danger" disabled>{{ t('admin.systemUserPage.revoke') }}</el-button>
              </el-tooltip>
              <el-button
                v-else
                size="small"
                type="danger"
                @click="revokeRole(row)"
              >
                Revoke
              </el-button>
            </template>
          </el-table-column>
        </el-table>
        
        <!-- Assign New Role -->
        <h5 style="margin-top: 24px;">Assign New Role:</h5>
        <el-form :model="roleForm" label-width="120px">
          <el-form-item :label="t('admin.systemUserPage.role')">
            <el-select v-model="roleForm.role_id" :placeholder="t('admin.systemUserPage.select_role')" style="width: 100%">
              <el-option 
                v-for="role in availableRoles" 
                :key="role.id"
                :label="`${role.name} - ${role.description}`"
                :value="role.id"
              />
            </el-select>
          </el-form-item>
          
          <el-form-item :label="t('admin.systemUserPage.scope')">
            <el-radio-group v-model="roleForm.resource_type">
              <el-radio value="global">{{ t('admin.systemUserPage.global') }}</el-radio>
            </el-radio-group>
          </el-form-item>
          

          <el-form-item>
            <el-button type="primary" @click="assignRole">
              Assign Role
            </el-button>
          </el-form-item>
        </el-form>
      </div>
    </el-dialog>

    <!-- Password Reset Dialog -->
    <el-dialog v-model="showResetPasswordDialogVisible" :title="t('admin.systemUserPage.reset_dialog_title')" width="500px">
      <div v-if="selectedUserForReset">
        <p style="margin-bottom: 16px;">
          Reset password for user: <strong>{{ selectedUserForReset.username }}</strong>
        </p>
        
        <el-form :model="resetPasswordForm" :rules="resetPasswordRules" ref="resetPasswordFormRef" label-width="140px">
          <el-form-item :label="t('admin.systemUserPage.new_password')" prop="new_password">
            <el-input 
              v-model="resetPasswordForm.new_password" 
              type="password" 
              :placeholder="t('admin.systemUserPage.enter_new_password')" 
              show-password 
            />
            <PasswordRuleHints :password="resetPasswordForm.new_password" />
          </el-form-item>
          
          <el-form-item :label="t('admin.systemUserPage.confirm_password')" prop="confirm_password">
            <el-input 
              v-model="resetPasswordForm.confirm_password" 
              type="password" 
              :placeholder="t('admin.systemUserPage.confirm_new_password')" 
              show-password 
            />
          </el-form-item>
          
          <el-form-item :label="t('admin.systemUserPage.force_change')">
            <el-checkbox v-model="resetPasswordForm.force_change">
              Require user to change password on next login
            </el-checkbox>
          </el-form-item>
        </el-form>
        
        <el-alert
          :title="t('admin.systemUserPage.important')"
          type="warning"
          :closable="false"
          style="margin-top: 16px;"
        >
          <p>{{ t('admin.systemUserPage.share_password') }}</p>
          <p v-if="resetPasswordForm.force_change">{{ t('admin.systemUserPage.force_change_hint') }}</p>
        </el-alert>
      </div>
      
      <template #footer>
        <span class="dialog-footer">
          <el-button @click="showResetPasswordDialogVisible = false">{{ t('common.cancel') }}</el-button>
          <el-button type="primary" :loading="resettingPassword" :disabled="!resetPasswordValid" @click="handleResetPassword">
            {{ t('admin.systemUserPage.reset_password') }}
          </el-button>
        </span>
      </template>
    </el-dialog>

    <RepositoryAccessDialog
      v-model="showAccessDialog"
      subject-type="auth_user"
      :subject-id="accessUserId"
      :username="accessUsername"
      @saved="loadUsers"
    />
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted, watch } from 'vue'
import { Plus, Search, Share, Key, MoreFilled, Delete } from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import type { FormInstance, FormRules } from 'element-plus'
import { useI18n } from 'vue-i18n'
import dayjs from 'dayjs'
import { authApi } from '@/api/auth'
import { rbacApi } from '@/api/rbac'
import { usersApi } from '@/api/users'
import type { ResourceType, Role, RoleAssignment } from '@/types'
import UserAvatar from '@/components/user/UserAvatar.vue'
import RepositoryAccessDialog from '@/components/admin/RepositoryAccessDialog.vue'
import PasswordRuleHints from '@/components/auth/PasswordRuleHints.vue'
import { isPasswordValid } from '@/utils/passwordPolicy'

const showAccessDialog = ref(false)
const accessUserId = ref<number | null>(null)
const accessUsername = ref('')
const openAccess = (row: any) => {
  accessUserId.value = row.id
  accessUsername.value = row.username
  showAccessDialog.value = true
}

const { t } = useI18n()
const loading = ref(false)
const creating = ref(false)
const users = ref<any[]>([])
const total = ref(0)
const currentPage = ref(1)
const pageSize = ref(20)
const searchQuery = ref('')
const statusFilter = ref<boolean | null>(null)
const showCreateDialog = ref(false)
const createFormRef = ref<FormInstance>()

// Delegation tracking
const usersWithDelegations = ref<Set<number>>(new Set())

// Role management state
const showRoleDialog = ref(false)
const selectedUser = ref<any>(null)
const currentRoles = ref<RoleAssignment[]>([])
const availableRoles = ref<Role[]>([])
const roleForm = reactive({
  role_id: null as number | null,
  resource_type: 'global',
  resource_id: '',
})

// Password reset state
const showResetPasswordDialogVisible = ref(false)
const selectedUserForReset = ref<any>(null)
const resettingPassword = ref(false)
const resetPasswordFormRef = ref<FormInstance>()
const resetPasswordForm = reactive({
  new_password: '',
  confirm_password: '',
  force_change: true,
})

const createForm = reactive({
  username: '',
  email: '',
  password: '',
  confirmPassword: '',
})

const createPasswordValid = computed(() => isPasswordValid(createForm.password))
const resetPasswordValid = computed(() => isPasswordValid(resetPasswordForm.new_password))

const validatePass = (rule: any, value: string, callback: any) => {
  if (value === '') {
    callback(new Error(t('admin.systemUserPage.input_password')))
  } else {
    if (createForm.confirmPassword !== '') {
      createFormRef.value?.validateField('confirmPassword')
    }
    callback()
  }
}

const validateResetNewPassword = (rule: any, value: string, callback: any) => {
  if (value === '') {
    callback(new Error(t('admin.systemUserPage.input_new_password')))
  } else {
    if (resetPasswordForm.confirm_password !== '') {
      resetPasswordFormRef.value?.validateField('confirm_password')
    }
    callback()
  }
}

const validatePass2 = (rule: any, value: string, callback: any) => {
  if (value === '') {
    callback(new Error(t('admin.systemUserPage.input_password_again')))
  } else if (value !== resetPasswordForm.new_password) {
    callback(new Error("Two inputs don't match!"))
  } else {
    callback()
  }
}

const validateCreatePass2 = (rule: any, value: string, callback: any) => {
  if (value === '') {
    callback(new Error(t('admin.systemUserPage.input_password_again')))
  } else if (value !== createForm.password) {
    callback(new Error("Two inputs don't match!"))
  } else {
    callback()
  }
}

const resetPasswordRules: FormRules = {
  new_password: [
    { validator: validateResetNewPassword, trigger: ['blur', 'change'] },
  ],
  confirm_password: [
    { validator: validatePass2, trigger: ['blur', 'change'] },
  ],
}

const createRules: FormRules = {
  username: [
    { required: true, message: t('admin.systemUserPage.input_username'), trigger: 'blur' },
    { min: 3, max: 20, message: t('admin.systemUserPage.username_length'), trigger: 'blur' },
  ],
  email: [
    { required: true, message: t('admin.systemUserPage.input_email'), trigger: 'blur' },
    { type: 'email', message: t('admin.systemUserPage.email_invalid'), trigger: 'blur' },
  ],
  password: [
    { validator: validatePass, trigger: ['blur', 'change'] },
  ],
  confirmPassword: [
    { validator: validateCreatePass2, trigger: ['blur', 'change'] },
  ],
}

const formatDate = (dateStr: string) => {
  return dayjs(dateStr).format('YYYY-MM-DD HH:mm')
}

// Check if user has delegated roles
const hasDelegatedRole = (userId: number): boolean => {
  return usersWithDelegations.value.has(userId)
}

// Load delegation information for a user
const loadUserDelegations = async (userId: number) => {
  try {
    const delegations = await rbacApi.getUserDelegations(userId, 'received', false)
    // Filter only active delegations (not expired and not revoked)
    const activeDelegations = delegations.filter(d => 
      d.is_delegated && 
      (!d.expires_at || new Date(d.expires_at) > new Date()) &&
      !d.revoked_at
    )
    
    if (activeDelegations.length > 0) {
      usersWithDelegations.value.add(userId)
    } else {
      usersWithDelegations.value.delete(userId)
    }
  } catch (error) {
    console.error(`Failed to load delegations for user ${userId}:`, error)
  }
}

const handleSearchClear = () => {
  searchQuery.value = ''
  loadUsers()
}

const loadUsers = async () => {
  loading.value = true
  try {
    // Build filter parameters for server-side filtering
    const activeFilter = statusFilter.value === null ? undefined : statusFilter.value
    const usernameFilter = searchQuery.value || undefined
    
    // Fetch auth users from backend API with filters
    const fetchedUsers = await usersApi.getAllUsers(500, activeFilter, usernameFilter)
    
    // Apply pagination on the filtered results
    total.value = fetchedUsers.length
    const start = (currentPage.value - 1) * pageSize.value
    const end = start + pageSize.value
    users.value = fetchedUsers.slice(start, end)
    
    // Load delegation information for displayed users
    await Promise.all(
      users.value.map(user => loadUserDelegations(user.id))
    )
  } catch (error) {
    console.error('Failed to load users:', error)
    ElMessage.error(t('admin.systemUserPage.load_failed'))
  } finally {
    loading.value = false
  }
}

const handleCreate = async () => {
  if (!createFormRef.value) return
  
  await createFormRef.value.validate(async (valid) => {
    if (valid) {
      if (!isPasswordValid(createForm.password)) return
      creating.value = true
      try {
        await authApi.adminCreateUser({
          username: createForm.username,
          email: createForm.email,
          password: createForm.password,
        })
        ElMessage.success(t('admin.systemUserPage.created_ok'))
        showCreateDialog.value = false
        // Reset form
        createForm.username = ''
        createForm.email = ''
        createForm.password = ''
        createForm.confirmPassword = ''
        loadUsers()
      } catch (error) {
        ElMessage.error(t('admin.systemUserPage.create_failed'))
      } finally {
        creating.value = false
      }
    }
  })
}

const handleAction = async (command: string, user: any) => {
  if (command === 'toggle') {
    await toggleUserStatus(user)
  } else if (command === 'reset') {
    showResetPasswordDialogHandler(user)
  } else if (command === 'delete') {
    await handleDeleteUser(user)
  } else if (command === 'projects') {
    openAccess(user)
  }
}

const toggleUserStatus = async (user: any) => {
  try {
    const action = user.is_active ? t('admin.systemUserPage.deactivate') : t('admin.systemUserPage.activate')
    await ElMessageBox.confirm(
      `Are you sure you want to ${action} this user?`,
      t('admin.systemUserPage.confirm'),
      { type: 'warning' }
    )
    
    // Call the appropriate API endpoint
    if (user.is_active) {
      await usersApi.deactivateUser(user.id)
    } else {
      await usersApi.activateUser(user.id)
    }
    
    ElMessage.success(t('admin.systemUserPage.toggle_ok', { action }))
    loadUsers()
  } catch (error: any) {
    if (error !== 'cancel') {
      console.error('Failed to toggle user status:', error)
      ElMessage.error(error.response?.data?.detail || t('admin.systemUserPage.operation_failed'))
    }
  }
}

const viewRoles = async (user: any) => {
  selectedUser.value = user
  showRoleDialog.value = true
  
  try {
    // Load current roles
    currentRoles.value = await rbacApi.getUserRoles(user.id)
    
    // Load available roles
    availableRoles.value = await rbacApi.getRoles()
  } catch (error) {
    ElMessage.error(t('admin.systemUserPage.role_info_failed'))
  }
}

const assignRole = async () => {
  if (!selectedUser.value || !roleForm.role_id) {
    ElMessage.warning(t('admin.systemUserPage.select_role_first'))
    return
  }
  
  try {
    await rbacApi.assignRole(selectedUser.value.id, {
      role_id: roleForm.role_id,
      resource_type: roleForm.resource_type as ResourceType,
      resource_id: roleForm.resource_id || null,
    })
    
    ElMessage.success(t('admin.systemUserPage.role_assigned'))
    
    // Close the dialog
    showRoleDialog.value = false
    
    // Reload current roles (in case dialog is reopened)
    currentRoles.value = await rbacApi.getUserRoles(selectedUser.value.id)
    
    // Reload the main user list to reflect changes
    await loadUsers()
    
    // Reset form
    roleForm.role_id = null
    roleForm.resource_type = 'global'
    roleForm.resource_id = ''
  } catch (error: any) {
    ElMessage.error(error.response?.data?.detail || 'Failed to assign role')
  }
}

/** Protected roles keep the platform manageable and cannot be revoked here. */
const isProtectedRole = (assignment: RoleAssignment) => assignment.role_name === 'system_admin'

const revokeRole = async (assignment: RoleAssignment) => {
  if (!selectedUser.value) return
  
  try {
    await ElMessageBox.confirm(
      t('admin.systemUserPage.revoke_confirm', { role: assignment.role_name }),
      t('admin.systemUserPage.revoke_confirm_title'),
      {
        type: 'warning',
        confirmButtonText: t('admin.systemUserPage.revoke'),
        cancelButtonText: t('common.cancel'),
      }
    )
    
    await rbacApi.revokeRole(
      selectedUser.value.id,
      assignment.role_id,
      assignment.resource_type,
      assignment.resource_id
    )
    
    ElMessage.success('Role revoked successfully')
    
    // Reload current roles
    currentRoles.value = await rbacApi.getUserRoles(selectedUser.value.id)
    
    // Reload the main user list to reflect changes
    await loadUsers()
  } catch (error: any) {
    if (error !== 'cancel') {
      ElMessage.error(error.response?.data?.detail || t('admin.systemUserPage.revoke_failed'))
    }
  }
}

// Reset form when dialog closes
watch(showRoleDialog, (visible) => {
  if (!visible) {
    selectedUser.value = null
    currentRoles.value = []
    availableRoles.value = []
    roleForm.role_id = null
    roleForm.resource_type = 'global'
    roleForm.resource_id = ''
  }
})

// Password reset functions
const showResetPasswordDialogHandler = (user: any) => {
  selectedUserForReset.value = user
  showResetPasswordDialogVisible.value = true
  // Reset form
  resetPasswordForm.new_password = ''
  resetPasswordForm.confirm_password = ''
  resetPasswordForm.force_change = true
}

const handleResetPassword = async () => {
  if (!resetPasswordFormRef.value || !selectedUserForReset.value) return
  
  await resetPasswordFormRef.value.validate(async (valid) => {
    if (valid) {
      if (!isPasswordValid(resetPasswordForm.new_password)) return
      resettingPassword.value = true
      try {
        await authApi.adminResetPassword(selectedUserForReset.value.id, {
          new_password: resetPasswordForm.new_password,
          force_change: resetPasswordForm.force_change,
        })
        
        ElMessage.success(t('admin.systemUserPage.password_reset_ok'))
        showResetPasswordDialogVisible.value = false
        
        // Clear sensitive data
        resetPasswordForm.new_password = ''
        resetPasswordForm.confirm_password = ''
      } catch (error: any) {
        console.error('Failed to reset password:', error)
        ElMessage.error(error.response?.data?.detail || t('admin.systemUserPage.password_reset_failed'))
      } finally {
        resettingPassword.value = false
      }
    }
  })
}

const handleDeleteUser = async (user: any) => {
  try {
    await ElMessageBox.confirm(
      t('admin.systemUserPage.delete_confirm', { name: user.username }),
      t('admin.systemUserPage.delete_confirm_title'),
      {
        type: 'warning',
        confirmButtonText: t('admin.systemUserPage.delete_confirm_button'),
        confirmButtonClass: 'el-button--danger',
        cancelButtonText: t('common.cancel'),
        dangerouslyUseHTMLString: false,
      }
    )
    
    await usersApi.deleteAuthUser(user.id)
    ElMessage.success(t('admin.systemUserPage.deleted_ok', { name: user.username }))
    loadUsers()
  } catch (error: any) {
    if (error !== 'cancel') {
      console.error('Failed to delete user:', error)
      ElMessage.error(error.response?.data?.detail || t('admin.systemUserPage.delete_failed'))
    }
  }
}

onMounted(() => {
  loadUsers()
})
</script>

<style scoped>
.user-management {
  padding: 20px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.card-header h1 {
  margin: 0;
  font-size: 20px;
}

.filter-form {
  margin-bottom: 20px;
}

.pagination-container {
  margin-top: 20px;
  display: flex;
  justify-content: flex-end;
}

.action-btns {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  white-space: nowrap;
}

/* icon-only buttons: drop Element Plus' sibling margin, the gap handles spacing */
.action-btns .el-button + .el-button {
  margin-left: 0;
}

.text-muted {
  color: var(--el-text-color-secondary);
  font-size: 13px;
}

.user-form {
  padding-right: 20px;
}

.dialog-footer {
  display: flex;
  justify-content: flex-end;
  gap: 12px;
}
</style>
