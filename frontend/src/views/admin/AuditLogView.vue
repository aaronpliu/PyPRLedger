<template>
  <div class="audit-log-container">
    <el-card>
      <template #header>
        <div class="card-header">
          <h1>{{ t('admin.audit_logs') }}</h1>
          <el-button type="success" @click="exportLogs">
            <el-icon><Download /></el-icon>
            Export
          </el-button>
        </div>
      </template>

      <!-- Filters -->
      <el-form :inline="true" class="filter-form">
        <el-form-item :label="t('admin.auditPage.username')">
          <el-input v-model="filters.username" :placeholder="t('admin.auditPage.search_username')" clearable style="width: 200px" />
        </el-form-item>
        
        <el-form-item :label="t('admin.auditPage.action')">
          <el-select v-model="filters.action" :placeholder="t('admin.auditPage.all_actions')" clearable style="width: 180px">
            <el-option label="CREATE" value="CREATE" />
            <el-option label="UPDATE" value="UPDATE" />
            <el-option label="DELETE" value="DELETE" />
            <el-option label="LOGIN" value="LOGIN" />
            <el-option label="LOGOUT" value="LOGOUT" />
          </el-select>
        </el-form-item>
        
        <el-form-item :label="t('admin.auditPage.resource_type')">
          <el-select v-model="filters.resource_type" :placeholder="t('admin.auditPage.all_types')" clearable style="width: 180px">
            <el-option :label="t('admin.auditPage.review')" value="review" />
            <el-option :label="t('admin.auditPage.score')" value="score" />
            <el-option :label="t('admin.auditPage.user')" value="user" />
            <el-option :label="t('admin.auditPage.role')" value="role" />
          </el-select>
        </el-form-item>
        
        <el-form-item :label="t('admin.auditPage.status')">
          <el-select v-model="filters.response_status" :placeholder="t('admin.auditPage.all_status')" clearable style="width: 150px">
            <el-option label="Success (2xx)" :value="200" />
            <el-option label="Client Error (4xx)" :value="400" />
            <el-option label="Server Error (5xx)" :value="500" />
          </el-select>
        </el-form-item>
        
        <el-form-item :label="t('admin.auditPage.date_range')">
          <el-date-picker
            v-model="dateRange"
            type="daterange"
            range-separator="to"
            :start-placeholder="t('admin.auditPage.start_date')"
            :end-placeholder="t('admin.auditPage.end_date')"
            style="width: 240px"
          />
        </el-form-item>
        
        <el-form-item>
          <el-button type="primary" @click="loadAuditLogs">
            <el-icon><Search /></el-icon>
            Search
          </el-button>
          <el-button @click="resetFilters">{{ t('common.reset') }}</el-button>
        </el-form-item>
      </el-form>

      <!-- Statistics -->
      <el-row :gutter="20" class="stats-row" v-if="stats">
        <el-col :span="6">
          <el-statistic title="Total Actions" :value="stats.total_actions" />
        </el-col>
        <el-col :span="6">
          <el-statistic title="Period (Days)" :value="stats.period_days" />
        </el-col>
        <el-col :span="6">
          <el-statistic title="Unique Users" :value="stats.top_actors?.length || 0" />
        </el-col>
        <el-col :span="6">
          <el-statistic title="Success Rate" :value="getSuccessRate()" suffix="%" :precision="1" />
        </el-col>
      </el-row>

      <!-- Audit Logs Table -->
      <el-table :data="logs" v-loading="loading" stripe style="width: 100%; margin-top: 20px">
        <el-table-column prop="id" :label="t('admin.auditPage.log_id')" width="90" />
        <el-table-column prop="action" :label="t('admin.auditPage.action')" min-width="140">
          <template #default="{ row }">
            <el-tag :type="getActionType(row.action)">{{ row.action }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="resource_type" :label="t('admin.auditPage.resource')" width="120" />
        <el-table-column prop="resource_id" :label="t('admin.auditPage.resource_id')" width="120" />
        <el-table-column prop="request_method" :label="t('admin.auditPage.method')" width="100">
          <template #default="{ row }">
            <el-tag size="small" :type="getMethodType(row.request_method)">
              {{ row.request_method }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="response_status" :label="t('admin.auditPage.status')" width="100">
          <template #default="{ row }">
            <el-tag :type="getStatusType(row.response_status)">
              {{ row.response_status }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="ip_address" :label="t('admin.auditPage.ip_address')" width="140" />
        <el-table-column prop="execution_time_ms" :label="t('admin.auditPage.exec_time')" width="120">
          <template #default="{ row }">
            {{ row.execution_time_ms }}ms
          </template>
        </el-table-column>
        <el-table-column prop="created_at" :label="t('admin.auditPage.timestamp')" width="180">
          <template #default="{ row }">
            {{ formatDate(row.created_at) }}
          </template>
        </el-table-column>
        <el-table-column :label="t('common.actions')" width="100" fixed="right">
          <template #default="{ row }">
            <el-button size="small" type="primary" @click="viewDetails(row)">
              {{ t('admin.auditPage.details') }}
            </el-button>
          </template>
        </el-table-column>
      </el-table>

      <!-- Pagination -->
      <div class="pagination-container">
        <el-pagination
          v-model:current-page="currentPage"
          v-model:page-size="pageSize"
          :total="total"
          :page-sizes="[20, 50, 100, 200]"
          layout="total, sizes, prev, pager, next, jumper"
          @size-change="loadAuditLogs"
          @current-change="loadAuditLogs"
        />
      </div>
    </el-card>

    <!-- Details Dialog -->
    <el-dialog v-model="showDetailsDialog" :title="t('admin.auditPage.details_title')" width="800px" class="audit-detail-dialog">
      <template v-if="selectedLog">
        <el-descriptions :column="1" border>
          <el-descriptions-item :label="t('admin.auditPage.log_id')">{{ selectedLog.id }}</el-descriptions-item>
          <el-descriptions-item :label="t('admin.auditPage.action')">{{ selectedLog.action }}</el-descriptions-item>
          <el-descriptions-item :label="t('admin.auditPage.resource_type')">{{ selectedLog.resource_type }}</el-descriptions-item>
          <el-descriptions-item :label="t('admin.auditPage.resource_id')">{{ selectedLog.resource_id }}</el-descriptions-item>
          <el-descriptions-item :label="t('admin.auditPage.request_method')">{{ selectedLog.request_method }}</el-descriptions-item>
          <el-descriptions-item :label="t('admin.auditPage.request_path')">
            <span class="text-ellipsis">{{ selectedLog.request_path }}</span>
          </el-descriptions-item>
          <el-descriptions-item :label="t('admin.auditPage.response_status')">{{ selectedLog.response_status }}</el-descriptions-item>
          <el-descriptions-item :label="t('admin.auditPage.ip_address')">{{ selectedLog.ip_address }}</el-descriptions-item>
          <el-descriptions-item :label="t('admin.auditPage.user_agent')">
            <span class="text-ellipsis">{{ selectedLog.user_agent }}</span>
          </el-descriptions-item>
          <el-descriptions-item :label="t('admin.auditPage.execution_time')">{{ selectedLog.execution_time_ms }}ms</el-descriptions-item>
          <el-descriptions-item :label="t('admin.auditPage.error_message')" v-if="selectedLog.error_message">
            <span class="text-ellipsis">{{ selectedLog.error_message }}</span>
          </el-descriptions-item>
          <el-descriptions-item :label="t('admin.auditPage.created_at')">{{ formatDate(selectedLog.created_at) }}</el-descriptions-item>
        </el-descriptions>

        <!-- JSON fields rendered outside the descriptions table for proper overflow handling -->
        <div v-if="selectedLog.old_values" class="json-section">
          <div class="json-label">{{ t('admin.auditPage.old_values') }}</div>
          <div class="json-block">
            <pre>{{ JSON.stringify(selectedLog.old_values, null, 2) }}</pre>
          </div>
        </div>
        <div v-if="selectedLog.new_values" class="json-section">
          <div class="json-label">{{ t('admin.auditPage.new_values') }}</div>
          <div class="json-block">
            <pre>{{ JSON.stringify(selectedLog.new_values, null, 2) }}</pre>
          </div>
        </div>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { Download, Search } from '@element-plus/icons-vue'
import { auditApi } from '@/api/audit'
import type { AuditLog, AuditStats, AuditLogQuery } from '@/types'
import { ElMessage } from 'element-plus'
import { useI18n } from 'vue-i18n'
import dayjs from 'dayjs'

const { t } = useI18n()
const loading = ref(false)
const logs = ref<AuditLog[]>([])
const stats = ref<AuditStats | null>(null)
const total = ref(0)
const currentPage = ref(1)
const pageSize = ref(50)
const showDetailsDialog = ref(false)
const selectedLog = ref<AuditLog | null>(null)
const dateRange = ref<[Date, Date] | null>(null)

const filters = reactive({
  username: null as string | null,
  action: null as string | null,
  resource_type: null as string | null,
  response_status: null as number | null,
})

const formatDate = (dateStr: string) => {
  return dayjs(dateStr).format('YYYY-MM-DD HH:mm:ss')
}

const getActionType = (action: string) => {
  const types: Record<string, any> = {
    CREATE: 'success',
    UPDATE: 'warning',
    DELETE: 'danger',
    LOGIN: 'info',
    LOGOUT: 'info',
  }
  return types[action] || 'info'
}

const getMethodType = (method: string | null) => {
  if (!method) return 'info'
  const types: Record<string, any> = {
    GET: '',
    POST: 'success',
    PUT: 'warning',
    DELETE: 'danger',
  }
  return types[method] || 'info'
}

const getStatusType = (status: number | null) => {
  if (!status) return 'info'
  if (status >= 200 && status < 300) return 'success'
  if (status >= 400 && status < 500) return 'warning'
  if (status >= 500) return 'danger'
  return 'info'
}

const getSuccessRate = () => {
  if (!stats.value || stats.value.total_actions === 0) return 0
  const successCount = Object.entries(stats.value.actions_by_status || {})
    .filter(([status]) => parseInt(status) >= 200 && parseInt(status) < 400)
    .reduce((sum, [, count]) => sum + count, 0)
  return (successCount / stats.value.total_actions) * 100
}

const loadAuditLogs = async () => {
  loading.value = true
  try {
    const params: AuditLogQuery = {
      limit: pageSize.value,
      offset: (currentPage.value - 1) * pageSize.value,
    }

    // Add filters only if they have values
    if (filters.username) {
      params.username = filters.username
    }
    if (filters.action) {
      params.action = filters.action
    }
    if (filters.resource_type) {
      params.resource_type = filters.resource_type
    }
    if (filters.response_status) {
      params.response_status = filters.response_status
    }

    if (dateRange.value && dateRange.value.length === 2) {
      params.start_date = dayjs(dateRange.value[0]).format('YYYY-MM-DD')
      params.end_date = dayjs(dateRange.value[1]).format('YYYY-MM-DD')
    }

    const data = await auditApi.getLogs(params)
    logs.value = data.logs
    total.value = data.total

    // Load stats
    stats.value = await auditApi.getStats(30)
  } catch (error) {
    ElMessage.error('Failed to load audit logs')
  } finally {
    loading.value = false
  }
}

const resetFilters = () => {
  filters.username = null
  filters.action = null
  filters.resource_type = null
  filters.response_status = null
  dateRange.value = null
  currentPage.value = 1
  loadAuditLogs()
}

const viewDetails = (log: AuditLog) => {
  selectedLog.value = log
  showDetailsDialog.value = true
}

const exportLogs = async () => {
  try {
    const blob = await auditApi.exportLogs({
      ...filters,
      format: 'csv',
    })
    
    const url = window.URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `audit-logs-${dayjs().format('YYYY-MM-DD')}.csv`
    document.body.appendChild(a)
    a.click()
    window.URL.revokeObjectURL(url)
    document.body.removeChild(a)
    
    ElMessage.success('Audit logs exported successfully')
  } catch (error) {
    ElMessage.error('Failed to export audit logs')
  }
}

onMounted(() => {
  loadAuditLogs()
})
</script>

<style scoped>
.audit-log-container {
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

.stats-row {
  margin-bottom: 20px;
}

.pagination-container {
  margin-top: 20px;
  display: flex;
  justify-content: flex-end;
}

.json-section {
  margin-top: 12px;
}

.json-label {
  font-weight: 700;
  font-size: 14px;
  color: var(--el-text-color-primary);
  margin-bottom: 6px;
}

.json-block {
  max-height: 300px;
  overflow: auto;
  border: 1px solid var(--el-border-color-light);
  border-radius: 4px;
  max-width: 100%;
}

.json-block pre {
  margin: 0;
  padding: 12px;
  white-space: pre;
  font-size: 13px;
  line-height: 1.5;
  tab-size: 2;
  color: var(--el-text-color-primary);
  word-break: break-all;
}

/* Text overflow for long single-line fields */
.text-ellipsis {
  display: inline-block;
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  vertical-align: middle;
}

/* Dark theme adjustments */
[data-theme='dark'] .json-block {
  border-color: var(--el-border-color-darker);
}

[data-theme='dark'] .json-block pre {
  background: var(--el-fill-color-dark);
  color: var(--el-text-color-primary);
}
</style>
