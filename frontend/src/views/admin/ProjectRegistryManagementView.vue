<template>
  <div class="project-registry-management">
    <el-card>
      <template #header>
        <div class="card-header">
          <h1>{{ t('admin.projectRegistry') }}</h1>
          <el-button type="primary" @click="showRegisterDialog = true">
            <el-icon><Plus /></el-icon>
            Register Project
          </el-button>
        </div>
      </template>

      <!-- Application Filter -->
      <el-form :inline="true" class="filter-form">
        <el-form-item :label="t('admin.projectRegistryPage.app')">
          <el-select v-model="selectedApp" :placeholder="t('admin.projectRegistryPage.all_applications')" clearable style="width: 250px" @change="handleFilterChange">
            <el-option 
              v-for="app in apps" 
              :key="app.app_name" 
              :label="`${app.app_name} (${app.project_count} projects)`" 
              :value="app.app_name" 
            />
          </el-select>
        </el-form-item>
        <el-form-item :label="t('common.search')">
          <el-input
            v-model="searchTerm"
            :placeholder="t('admin.projectRegistryPage.search_placeholder')"
            clearable
            style="width: 320px"
            @clear="handleFilterChange"
            @keyup.enter="handleFilterChange"
          />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="handleFilterChange">
            <el-icon><Search /></el-icon>
            Search
          </el-button>
        </el-form-item>
      </el-form>

      <!-- Projects Table -->
      <el-table :data="projects" v-loading="loading" stripe>
        <el-table-column prop="id" label="ID" width="80" />
        <el-table-column prop="app_name" :label="t('admin.projectRegistryPage.app')" width="180" />
        <el-table-column :label="t('admin.projectRegistryPage.app_alias')" width="220">
          <template #default="{ row }">
            <div class="alias-cell">
              <!-- An empty alias is not a gap: it means the application name is asked for -->
              <span v-if="row.app_alias" class="alias-value" data-test="app-alias">
                {{ row.app_alias }}
              </span>
              <span v-else class="alias-follows">Follows {{ row.app_name }}</span>
              <!-- The alias is edited where it is read, not from a column of actions
                   that belongs to the row as a whole -->
              <el-button
                link
                type="primary"
                size="small"
                data-test="edit-alias"
                @click="handleEditAlias(row)"
              >
                Edit
              </el-button>
            </div>
          </template>
        </el-table-column>
        <el-table-column :label="t('admin.projectRegistryPage.kind')" width="170">
          <template #default="{ row }">
            <!-- What a registration is, set where it is read. Empty is a choice of its
                 own: it is where every registration starts, and what keeps behaving as
                 it always did - the pages that read an application's releases leave out
                 what is marked as a package and offer everything else. -->
            <el-select
              :model-value="row.registry_kind ?? ''"
              size="small"
              style="width: 100%"
              data-test="kind-select"
              @change="(value: string) => handleKindChange(row, value)"
            >
              <el-option :label="t('admin.projectRegistryPage.not_set')" value="" />
              <el-option :label="t('admin.projectRegistryPage.kind_application')" value="application" />
              <el-option :label="t('admin.projectRegistryPage.kind_package')" value="package" />
            </el-select>
          </template>
        </el-table-column>
        <el-table-column prop="project_key" :label="t('admin.projectRegistryPage.project_key')" width="150" />
        <el-table-column prop="repository_slug" :label="t('admin.projectRegistryPage.repository_slug')" min-width="200" />
        <el-table-column prop="git_provider" :label="t('admin.projectRegistryPage.git_provider')" width="180">
          <template #default="{ row }">
            <el-tag :type="getProviderTagType(row.git_provider)" size="small">
              {{ getProviderLabel(row.git_provider) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="description" :label="t('common.description')" min-width="200" show-overflow-tooltip />
        <el-table-column prop="created_date" :label="t('common.created')" width="180">
          <template #default="{ row }">
            {{ formatDate(row.created_date) }}
          </template>
        </el-table-column>
        <el-table-column :label="t('common.actions')" width="220" fixed="right">
          <template #default="{ row }">
            <!-- What is about the row as a whole: what it is and what it is called are
                 set in their own columns -->
            <el-button size="small" type="primary" @click="handleUpdate(row)">
              {{ t('admin.projectRegistryPage.move_app') }}
            </el-button>
            <el-button size="small" type="danger" @click="handleUnregister(row)">
              {{ t('admin.projectRegistryPage.unregister') }}
            </el-button>
          </template>
        </el-table-column>
      </el-table>

      <!-- Pagination -->
      <div class="pagination-container">
        <el-pagination
          v-model:current-page="currentPage"
          v-model:page-size="pageSize"
          :page-sizes="[10, 20, 50, 100]"
          :total="totalItems"
          layout="total, sizes, prev, pager, next, jumper"
          @size-change="handleSizeChange"
          @current-change="handlePageChange"
        />
      </div>
    </el-card>

    <!-- Register Project Dialog -->
    <el-dialog v-model="showRegisterDialog" :title="t('admin.projectRegistryPage.register_title')" width="600px">
      <el-form :model="registerForm" :rules="registerRules" ref="registerFormRef" label-width="140px">
        <el-form-item :label="t('admin.projectRegistryPage.app_name')" prop="appName">
          <el-input v-model="registerForm.appName" placeholder="e.g., ECOMMERCE, MOBILE-APP" />
        </el-form-item>
        
        <el-form-item label="Project Key" prop="projectKey">
          <el-select 
            v-model="registerForm.projectKey" 
            :placeholder="t('admin.projectRegistryPage.select_project_key')" 
            filterable
            style="width: 100%"
          >
            <el-option 
              v-for="project in availableProjects" 
              :key="project.project_key" 
              :label="`${project.project_key} - ${project.project_name}`" 
              :value="project.project_key" 
            />
          </el-select>
        </el-form-item>
        
        <el-form-item label="Repository Slug" prop="repositorySlug">
          <el-select 
            v-model="registerForm.repositorySlug" 
            :placeholder="t('admin.projectRegistryPage.select_repository_slug')" 
            filterable
            :disabled="!registerForm.projectKey"
            :loading="loadingRepositories"
            style="width: 100%"
          >
            <el-option 
              v-for="repo in availableRepositories" 
              :key="repo.repository_slug" 
              :label="`${repo.repository_slug} - ${repo.repository_name}`" 
              :value="repo.repository_slug" 
            />
          </el-select>
        </el-form-item>
        
        <el-form-item label="Git Provider" prop="gitProvider">
          <el-select v-model="registerForm.gitProvider" style="width: 100%">
            <el-option
              v-for="option in GIT_PROVIDER_OPTIONS"
              :key="option.value"
              :label="option.label"
              :value="option.value"
            />
          </el-select>
        </el-form-item>

        <el-form-item :label="t('admin.projectRegistryPage.app_alias')" prop="appAlias">
          <el-input
            v-model="registerForm.appAlias"
            maxlength="64"
            placeholder="Optional - follows the application name when empty"
          />
          <div class="field-hint">{{ t('admin.projectRegistryPage.alias_hint') }}</div>
        </el-form-item>

        <el-form-item :label="t('admin.projectRegistryPage.kind')" prop="registryKind">
          <el-select v-model="registerForm.registryKind" style="width: 100%">
            <el-option :label="t('admin.projectRegistryPage.kind_application')" value="application" />
            <el-option :label="t('admin.projectRegistryPage.kind_package')" value="package" />
            <el-option :label="t('admin.projectRegistryPage.not_set')" value="" />
          </el-select>
          <div class="field-hint">{{ t('admin.projectRegistryPage.kind_hint') }}</div>
        </el-form-item>

        <el-form-item label="Description" prop="description">
          <el-input 
            v-model="registerForm.description" 
            type="textarea" 
            :rows="3"
            :placeholder="t('admin.projectRegistryPage.optional_description')" 
          />
        </el-form-item>
      </el-form>
      
      <template #footer>
        <span class="dialog-footer">
          <el-button @click="showRegisterDialog = false">Cancel</el-button>
          <el-button type="primary" :loading="registering" @click="handleRegister">
            {{ t('admin.projectRegistryPage.register') }}
          </el-button>
        </span>
      </template>
    </el-dialog>

    <!-- Update Project Dialog -->
    <el-dialog v-model="showUpdateDialog" :title="t('admin.projectRegistryPage.move_title')" width="600px">
      <el-form :model="updateForm" :rules="updateRules" ref="updateFormRef" label-width="140px">
        <el-alert 
          :title="`Current: ${selectedProject?.app_name}`" 
          type="info" 
          :closable="false"
          style="margin-bottom: 16px;"
        />
        
        <el-form-item label="Project Key">
          <el-input :value="selectedProject?.project_key" disabled />
        </el-form-item>
        
        <el-form-item label="Repository Slug">
          <el-input :value="selectedProject?.repository_slug" disabled />
        </el-form-item>
        
        <el-form-item :label="t('admin.projectRegistryPage.new_application')" prop="newAppName">
          <el-input v-model="updateForm.newAppName" :placeholder="t('admin.projectRegistryPage.new_application_placeholder')" />
        </el-form-item>
      </el-form>
      
      <template #footer>
        <span class="dialog-footer">
          <el-button @click="showUpdateDialog = false">Cancel</el-button>
          <el-button type="primary" :loading="updating" @click="handleUpdateSubmit">
            Update
          </el-button>
        </span>
      </template>
    </el-dialog>

    <!-- App Alias Dialog -->
    <el-dialog v-model="showAliasDialog" :title="t('admin.projectRegistryPage.alias_title')" width="600px">
      <el-form :model="aliasForm" label-width="140px">
        <el-form-item label="Project Key">
          <el-input :value="selectedProject?.project_key" disabled />
        </el-form-item>

        <el-form-item label="Repository Slug">
          <el-input :value="selectedProject?.repository_slug" disabled />
        </el-form-item>

        <el-form-item :label="t('admin.projectRegistryPage.app')">
          <el-input :value="selectedProject?.app_name" disabled />
        </el-form-item>

        <el-form-item label="App alias">
          <el-input
            v-model="aliasForm.appAlias"
            maxlength="64"
            show-word-limit
            clearable
            :placeholder="aliasPlaceholder"
          />
          <div class="field-hint">{{ t('admin.projectRegistryPage.alias_hint') }}</div>
        </el-form-item>
      </el-form>

      <template #footer>
        <span class="dialog-footer">
          <el-button @click="showAliasDialog = false">Cancel</el-button>
          <el-button type="primary" :loading="updatingAlias" @click="handleAliasSubmit">
            {{ t('common.save') }}
          </el-button>
        </span>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, reactive, onMounted, watch } from 'vue'
import { Plus, Search } from '@element-plus/icons-vue'
import { projectRegistryApi } from '@/api/projectRegistry'
import { projectsApi } from '@/api/projects'
import type { ProjectRegistry, AppInfo } from '@/api/projectRegistry'
import type { ProjectSummary, RepositorySummary } from '@/api/projects'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import { useI18n } from 'vue-i18n'
import dayjs from 'dayjs'
import {
  DEFAULT_GIT_PROVIDER,
  GIT_PROVIDER_OPTIONS,
  getGitProviderLabel,
  getGitProviderTagType,
} from '@/constants/gitProvider'

const { t } = useI18n()

// State
const loading = ref(false)
const registering = ref(false)
const updating = ref(false)
const apps = ref<AppInfo[]>([])
const projects = ref<ProjectRegistry[]>([])
const selectedApp = ref<string | null>(null)
const selectedProject = ref<ProjectRegistry | null>(null)

// Pagination
const currentPage = ref(1)
const pageSize = ref(20)
const totalItems = ref(0)
const searchTerm = ref('')

// Dropdown data
const availableProjects = ref<ProjectSummary[]>([])
const availableRepositories = ref<RepositorySummary[]>([])
const loadingRepositories = ref(false)

// Dialogs
const showRegisterDialog = ref(false)
const showUpdateDialog = ref(false)
const showAliasDialog = ref(false)

// Forms
const registerFormRef = ref<FormInstance>()
const updateFormRef = ref<FormInstance>()

const registerForm = reactive({
  appName: '',
  projectKey: '',
  repositorySlug: '',
  gitProvider: DEFAULT_GIT_PROVIDER,
  appAlias: '',
  // the dialog opens on the choice this page exists for - an application - with
  // "Not set" beside it, which is what keeps a registration that says nothing
  // behaving as it always did
  registryKind: 'application',
  description: '',
})

const getProviderLabel = (provider: string) => getGitProviderLabel(provider)

const getProviderTagType = (provider: string) => getGitProviderTagType(provider)

const updateForm = reactive({
  newAppName: '',
})

const updatingAlias = ref(false)
const aliasForm = reactive({
  appAlias: '',
})

/** An empty alias is the application name, so the field says which one it would be. */
const aliasPlaceholder = computed(
  () => `Follows the application name (${selectedProject.value?.app_name ?? ''})`
)

// Watch for project key changes to load repositories
watch(
  () => registerForm.projectKey,
  async (newProjectKey) => {
    if (newProjectKey) {
      await loadRepositoriesForProject(newProjectKey)
      // Clear repository slug when project changes
      registerForm.repositorySlug = ''
    } else {
      availableRepositories.value = []
    }
  }
)

// Validation rules
const registerRules: FormRules = {
  appName: [
    { required: true, message: 'Please input application name', trigger: 'blur' },
    { min: 1, max: 64, message: 'Length should be 1 to 64 characters', trigger: 'blur' },
  ],
  projectKey: [
    { required: true, message: 'Please input project key', trigger: 'blur' },
    { min: 1, max: 32, message: 'Length should be 1 to 32 characters', trigger: 'blur' },
  ],
  repositorySlug: [
    { required: true, message: 'Please input repository slug', trigger: 'blur' },
    { min: 1, max: 128, message: 'Length should be 1 to 128 characters', trigger: 'blur' },
  ],
}

const updateRules: FormRules = {
  newAppName: [
    { required: true, message: 'Please input new application name', trigger: 'blur' },
    { min: 1, max: 64, message: 'Length should be 1 to 64 characters', trigger: 'blur' },
  ],
}

// Utility functions
const formatDate = (dateStr: string) => {
  return dayjs(dateStr).format('YYYY-MM-DD HH:mm:ss')
}

// Data loading
const loadApps = async () => {
  try {
    apps.value = await projectRegistryApi.listApps()
  } catch (error) {
    console.error('Failed to load apps:', error)
    ElMessage.error(t('admin.projectRegistryPage.load_apps_failed'))
  }
}

const loadAvailableProjects = async () => {
  try {
    availableProjects.value = await projectsApi.getAllProjects()
  } catch (error) {
    console.error('Failed to load projects:', error)
    ElMessage.error(t('admin.projectRegistryPage.load_dropdown_failed'))
  }
}

const loadRepositoriesForProject = async (projectKey: string) => {
  if (!projectKey) {
    availableRepositories.value = []
    return
  }
  
  loadingRepositories.value = true
  try {
    availableRepositories.value = await projectsApi.getProjectRepositories(projectKey)
  } catch (error) {
    console.error('Failed to load repositories:', error)
    ElMessage.error(t('admin.projectRegistryPage.load_repos_failed'))
    availableRepositories.value = []
  } finally {
    loadingRepositories.value = false
  }
}

const loadProjects = async () => {
  loading.value = true
  try {
    const response = await projectRegistryApi.listRegistryProjectsPaginated({
      app_name: selectedApp.value || undefined,
      search: searchTerm.value || undefined,
      page: currentPage.value,
      page_size: pageSize.value,
    })
    projects.value = response.items
    totalItems.value = response.total
  } catch (error) {
    console.error('Failed to load projects:', error)
    ElMessage.error(t('admin.projectRegistryPage.load_projects_failed'))
    projects.value = []
    totalItems.value = 0
  } finally {
    loading.value = false
  }
}

const handleFilterChange = () => {
  currentPage.value = 1
  loadProjects()
}

const handlePageChange = (page: number) => {
  currentPage.value = page
  loadProjects()
}

const handleSizeChange = (size: number) => {
  pageSize.value = size
  currentPage.value = 1
  loadProjects()
}

// Actions
const handleRegister = async () => {
  if (!registerFormRef.value) return
  
  await registerFormRef.value.validate(async (valid) => {
    if (valid) {
      registering.value = true
      try {
        await projectRegistryApi.registerProject(
          registerForm.appName,
          registerForm.projectKey,
          registerForm.repositorySlug,
          registerForm.description || undefined,
          registerForm.gitProvider,
          registerForm.appAlias || undefined,
          registerForm.registryKind
        )
        ElMessage.success(t('admin.projectRegistryPage.registered'))
        showRegisterDialog.value = false
        // Reset form
        registerForm.appName = ''
        registerForm.projectKey = ''
        registerForm.repositorySlug = ''
        registerForm.gitProvider = DEFAULT_GIT_PROVIDER
        registerForm.appAlias = ''
        registerForm.registryKind = 'application'
        registerForm.description = ''
        // Reload data
        await loadApps()
        await loadProjects()
      } catch (error: any) {
        const message = error.response?.data?.detail?.message || 'Failed to register project'
        ElMessage.error(message)
      } finally {
        registering.value = false
      }
    }
  })
}

const handleUpdate = (project: ProjectRegistry) => {
  selectedProject.value = project
  updateForm.newAppName = ''
  showUpdateDialog.value = true
}

const handleUpdateSubmit = async () => {
  if (!updateFormRef.value || !selectedProject.value) return
  
  await updateFormRef.value.validate(async (valid) => {
    if (valid && selectedProject.value) {
      updating.value = true
      try {
        await projectRegistryApi.updateProjectApp(
          selectedProject.value.project_key,
          selectedProject.value.repository_slug,
          updateForm.newAppName
        )
        ElMessage.success(t('admin.projectRegistryPage.updated'))
        showUpdateDialog.value = false
        // Reload data
        await loadApps()
        await loadProjects()
      } catch (error: any) {
        const message = error.response?.data?.detail?.message || 'Failed to update project'
        ElMessage.error(message)
      } finally {
        updating.value = false
      }
    }
  })
}

/**
 * Set, change, or take back what a registration is.
 *
 * The pages that read an application's releases leave out what is marked as a
 * package and offer everything else, so an empty value is how an administrator
 * returns a repository to the behaviour an unclassified one gets.
 */
const handleKindChange = async (project: ProjectRegistry, kind: string) => {
  try {
    await projectRegistryApi.updateRegistryKind(
      project.project_key,
      project.repository_slug,
      kind === '' ? null : (kind as 'application' | 'package')
    )
    ElMessage.success(
      kind === ''
        ? t('admin.projectRegistryPage.kind_unset', {
            path: `${project.project_key}/${project.repository_slug}`,
          })
        : t('admin.projectRegistryPage.kind_set', {
            path: `${project.project_key}/${project.repository_slug}`,
            kind,
          })
    )
    await loadProjects()
  } catch (error: any) {
    const message = error.response?.data?.detail?.message || t('admin.projectRegistryPage.kind_failed')
    ElMessage.error(message)
  }
}

const handleEditAlias = (project: ProjectRegistry) => {
  selectedProject.value = project
  // the stored alias, not the effective name: an empty field keeps following
  aliasForm.appAlias = project.app_alias ?? ''
  showAliasDialog.value = true
}

const handleAliasSubmit = async () => {
  if (!selectedProject.value) return

  updatingAlias.value = true
  try {
    const result = await projectRegistryApi.updateAppAlias(
      selectedProject.value.project_key,
      selectedProject.value.repository_slug,
      aliasForm.appAlias.trim()
    )
    ElMessage.success(
      t('admin.projectRegistryPage.alias_saved', { name: result.dependency_app_name })
    )
    showAliasDialog.value = false
    await loadProjects()
  } catch (error: any) {
    const message = error.response?.data?.detail?.message || t('admin.projectRegistryPage.alias_failed')
    ElMessage.error(message)
  } finally {
    updatingAlias.value = false
  }
}

const handleUnregister = async (project: ProjectRegistry) => {
  try {
    await ElMessageBox.confirm(
      t('admin.projectRegistryPage.unregister_confirm', { path: `${project.project_key}/${project.repository_slug}` }),
      t('admin.projectRegistryPage.unregister_confirm_title'),
      { type: 'warning' }
    )
    
    await projectRegistryApi.unregisterProject(project.project_key, project.repository_slug)
    ElMessage.success(t('admin.projectRegistryPage.unregistered'))
    // Reload data
    await loadApps()
    await loadProjects()
  } catch (error: any) {
    if (error !== 'cancel') {
      const message = error.response?.data?.detail?.message || 'Failed to unregister project'
      ElMessage.error(message)
    }
  }
}

// Lifecycle
onMounted(async () => {
  // Load apps first, then load projects (which depends on apps list)
  await loadApps()
  await loadProjects()
  // Load available projects for dropdown
  await loadAvailableProjects()
})
</script>

<style scoped>
.project-registry-management {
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
  display: flex;
  justify-content: flex-end;
  margin-top: 20px;
}

.dialog-footer {
  display: flex;
  justify-content: flex-end;
  gap: 12px;
}

/* the alias, with the action that edits it beside what it says */
.alias-cell {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

/* the name the dependency database is asked for, when it differs from the app */
.alias-value {
  font-family: var(--el-font-family-mono, monospace);
}

/* an empty alias is the application name, said rather than left blank */
.alias-follows {
  color: var(--el-text-color-secondary);
  font-size: 12px;
}

.field-hint {
  margin-top: 4px;
  color: var(--el-text-color-secondary);
  font-size: 12px;
  line-height: 1.5;
}
</style>
