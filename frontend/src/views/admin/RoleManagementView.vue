<template>
  <div class="role-management">
    <el-card>
      <template #header>
        <div class="card-header">
          <h1>{{ t('admin.role_management') }}</h1>
          <el-button type="primary" @click="showCreateDialog = true">
            <el-icon><Plus /></el-icon>
            {{ t('common.add') }}
          </el-button>
        </div>
      </template>

      <!-- Roles Table -->
      <el-table :data="roles" v-loading="loading" stripe>
        <el-table-column prop="id" label="ID" width="80" />
        <el-table-column prop="name" :label="t('admin.rolePage.name')" width="200" />
        <el-table-column prop="description" :label="t('common.description')" min-width="250" />
        <el-table-column prop="created_at" :label="t('common.created')" width="180">
          <template #default="{ row }">
            {{ formatDate(row.created_at) }}
          </template>
        </el-table-column>
        <el-table-column :label="t('common.actions')" width="100" fixed="right" align="right">
          <template #default="{ row }">
            <el-tooltip :content="t('common.edit')" placement="top">
              <el-button link type="primary" @click="editRole(row)">
                <el-icon><Edit /></el-icon>
              </el-button>
            </el-tooltip>
            <el-tooltip :content="t('common.delete')" placement="top">
              <el-button link type="danger" @click="confirmDelete(row)">
                <el-icon><Delete /></el-icon>
              </el-button>
            </el-tooltip>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- Create/Edit Role Dialog -->
    <el-dialog
      v-model="showCreateDialog"
      :title="editingRole ? t('admin.rolePage.edit_title') : t('admin.rolePage.add_title')"
      width="700px"
    >
      <el-form :model="roleForm" :rules="roleRules" ref="roleFormRef" label-width="120px">
        <el-form-item :label="t('admin.rolePage.name')" prop="name">
          <el-input v-model="roleForm.name" :placeholder="t('admin.rolePage.name_placeholder')" />
        </el-form-item>
        
        <el-form-item :label="t('common.description')">
          <el-input
            v-model="roleForm.description"
            type="textarea"
            :rows="3"
            :placeholder="t('admin.rolePage.description_placeholder')"
          />
        </el-form-item>
        
        <el-form-item :label="t('admin.rolePage.permissions')">
          <el-checkbox-group v-model="roleForm.permissions">
            <el-checkbox label="read">{{ t('admin.rolePage.perm_read') }}</el-checkbox>
            <el-checkbox label="create">{{ t('admin.rolePage.perm_create') }}</el-checkbox>
            <el-checkbox label="update">{{ t('admin.rolePage.perm_update') }}</el-checkbox>
            <el-checkbox label="delete">{{ t('admin.rolePage.perm_delete') }}</el-checkbox>
            <el-checkbox label="admin">{{ t('admin.rolePage.perm_admin') }}</el-checkbox>
          </el-checkbox-group>
        </el-form-item>
      </el-form>
      
      <template #footer>
        <el-button @click="showCreateDialog = false">{{ t('common.cancel') }}</el-button>
        <el-button type="primary" :loading="saving" @click="handleSave">
          {{ editingRole ? t('common.update') : t('common.create') }}
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { Delete, Edit, Plus } from '@element-plus/icons-vue'
import { rbacApi } from '@/api/rbac'
import type { Role } from '@/types'
import { ElMessage, ElMessageBox } from 'element-plus'
import type { FormInstance, FormRules } from 'element-plus'
import { useI18n } from 'vue-i18n'
import dayjs from 'dayjs'

const { t } = useI18n()
const loading = ref(false)
const saving = ref(false)
const roles = ref<Role[]>([])
const showCreateDialog = ref(false)
const editingRole = ref<Role | null>(null)
const roleFormRef = ref<FormInstance>()

const roleForm = reactive({
  name: '',
  description: '',
  permissions: [] as string[],
})

const roleRules: FormRules = {
  name: [
    { required: true, message: t('admin.rolePage.name_required'), trigger: 'blur' },
    { min: 2, max: 50, message: t('admin.rolePage.name_length'), trigger: 'blur' },
  ],
}

const formatDate = (dateStr: string) => {
  return dayjs(dateStr).format('YYYY-MM-DD HH:mm')
}

const loadRoles = async () => {
  loading.value = true
  try {
    const data = await rbacApi.getRoles()
    roles.value = data
  } catch (error) {
    ElMessage.error(t('admin.rolePage.load_failed'))
  } finally {
    loading.value = false
  }
}

const editRole = (role: Role) => {
  editingRole.value = role
  roleForm.name = role.name
  roleForm.description = role.description || ''
  // Extract permissions from role.permissions object
  roleForm.permissions = Object.keys(role.permissions || {})
  showCreateDialog.value = true
}

const handleSave = async () => {
  if (!roleFormRef.value) return
  
  await roleFormRef.value.validate(async (valid) => {
    if (valid) {
      saving.value = true
      try {
        if (editingRole.value) {
          // Update existing role
          await rbacApi.updateRole(editingRole.value.id, {
            name: roleForm.name,
            description: roleForm.description,
            permissions: roleForm.permissions.reduce((acc, perm) => {
              acc[perm] = ['*']
              return acc
            }, {} as Record<string, string[]>),
          })
          ElMessage.success(t('admin.rolePage.updated'))
        } else {
          // Create new role
          await rbacApi.createRole({
            name: roleForm.name,
            description: roleForm.description,
            permissions: roleForm.permissions.reduce((acc, perm) => {
              acc[perm] = ['*']
              return acc
            }, {} as Record<string, string[]>),
          })
          ElMessage.success(t('admin.rolePage.created'))
        }
        
        showCreateDialog.value = false
        resetForm()
        loadRoles()
      } catch (error) {
        ElMessage.error(editingRole.value ? t('admin.rolePage.update_failed') : t('admin.rolePage.create_failed'))
      } finally {
        saving.value = false
      }
    }
  })
}

const confirmDelete = async (role: Role) => {
  try {
    await ElMessageBox.confirm(
      t('admin.rolePage.delete_confirm', { name: role.name }),
      t('common.confirm_delete'),
      { type: 'warning' }
    )

    // The RBAC API can revoke a role from a user, but it has no route that
    // deletes a role - so this button used to claim success and change nothing.
    // Until the endpoint exists, the action says so instead of lying.
    ElMessage.warning(t('admin.rolePage.delete_unavailable'))
    loadRoles()
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error(t('admin.rolePage.delete_failed'))
    }
  }
}

const resetForm = () => {
  editingRole.value = null
  roleForm.name = ''
  roleForm.description = ''
  roleForm.permissions = []
}

onMounted(() => {
  loadRoles()
})
</script>

<style scoped>
.role-management {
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
</style>
