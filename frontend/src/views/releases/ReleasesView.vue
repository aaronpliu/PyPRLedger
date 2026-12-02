<template>
  <div class="releases-container">
    <el-card shadow="never" class="context-card">
      <template #header>
        <div class="card-header">
          <div>
            <h2>{{ t('releaseDiff.title') }}</h2>
            <p class="subtitle">{{ t('releaseDiff.subtitle') }}</p>
          </div>
          <!-- The report actions live beside the fold: they act on the results
               below, so they stay reachable even with the coordinates collapsed -->
          <div class="card-header-actions">
            <el-button
              size="small"
              :icon="Download"
              :disabled="!hasAnyResult"
              @click="exportReport('both')"
            >
              {{ t('releaseDiff.report_export_both') }}
            </el-button>
            <el-dropdown
              trigger="click"
              :disabled="!hasAnyResult"
              @command="(command: string) => captureReport(bothSections, 'release-report', command)"
            >
              <el-button size="small" :icon="Camera" :disabled="!hasAnyResult">
                {{ t('releaseDiff.screenshot_both') }}
              </el-button>
              <template #dropdown>
                <el-dropdown-menu>
                  <el-dropdown-item command="download">
                    {{ t('releaseDiff.screenshot_download') }}
                  </el-dropdown-item>
                  <el-dropdown-item command="copy">
                    {{ t('releaseDiff.screenshot_copy') }}
                  </el-dropdown-item>
                  <el-dropdown-item v-if="shareSupported" command="share">
                    {{ t('releaseDiff.screenshot_share') }}
                  </el-dropdown-item>
                </el-dropdown-menu>
              </template>
            </el-dropdown>
            <!-- The coordinates fold away so the results get the room, and they are
                 what a reader comes back to change one ref at a time -->
            <el-button
              class="panel-toggle"
              :class="{ 'is-collapsed': !coordinatesOpen }"
              text
              :icon="ArrowDown"
              :aria-expanded="coordinatesOpen ? 'true' : 'false'"
              :aria-label="coordinatesOpen ? t('common.collapse') : t('common.expand')"
              data-test="coordinates-toggle"
              @click="coordinatesOpen = !coordinatesOpen"
            />
          </div>
        </div>
      </template>

      <div class="panel-body" :class="{ 'is-collapsed': !coordinatesOpen }">
      <!-- Repository coordinates shared by both tools -->
      <el-form :model="repo" label-width="150px" class="repo-form">
        <el-row :gutter="16">
          <el-col :xs="24" :sm="12" :md="6">
            <el-form-item :label="t('releaseDiff.project_key')" required>
              <el-select
                v-model="repo.project_key"
                filterable
                clearable
                allow-create
                :loading="projectsLoading"
                :placeholder="t('releaseDiff.select_project')"
                style="width: 100%"
              >
                <el-option
                  v-for="project in projects"
                  :key="project.project_key"
                  :label="project.project_key"
                  :value="project.project_key"
                >
                  <span class="option-key">{{ project.project_key }}</span>
                  <span v-if="secondaryName(project.project_key, project.project_name)" class="option-name">
                    {{ project.project_name }}
                  </span>
                </el-option>
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :xs="24" :sm="12" :md="6">
            <el-form-item :label="t('releaseDiff.repository_slug')" required>
              <el-select
                v-model="repo.repository_slug"
                filterable
                clearable
                allow-create
                :disabled="!repo.project_key"
                :loading="repositoriesLoading"
                :placeholder="t('releaseDiff.select_repository')"
                style="width: 100%"
              >
                <el-option
                  v-for="repository in repositories"
                  :key="repository.repository_slug"
                  :label="repository.repository_slug"
                  :value="repository.repository_slug"
                >
                  <span class="option-key">{{ repository.repository_slug }}</span>
                  <span
                    v-if="secondaryName(repository.repository_slug, repository.repository_name)"
                    class="option-name"
                  >
                    {{ repository.repository_name }}
                  </span>
                </el-option>
              </el-select>
            </el-form-item>
          </el-col>
          <el-col v-if="isCloudProvider" :xs="24" :sm="12" :md="6">
            <el-form-item :label="t('releaseDiff.workspace_slug')">
              <el-tooltip
                :content="t('releaseDiff.workspace_slug_help')"
                placement="top"
                :show-after="100"
              >
                <el-select
                  v-model="repo.workspace_slug"
                  filterable
                  clearable
                  allow-create
                  default-first-option
                  :loading="workspacesLoading"
                  :placeholder="t('releaseDiff.workspace_slug_placeholder')"
                  style="width: 100%"
                >
                  <el-option
                    v-for="workspace in cloudWorkspaces"
                    :key="workspace.slug"
                    :label="workspace.slug"
                    :value="workspace.slug"
                  >
                    <span class="option-key">{{ workspace.slug }}</span>
                    <span
                      v-if="secondaryName(workspace.slug, workspace.name)"
                      class="option-name"
                    >
                      {{ workspace.name }}
                    </span>
                  </el-option>
                </el-select>
              </el-tooltip>
            </el-form-item>
          </el-col>
          <el-col :xs="24" :sm="12" :md="6">
            <el-form-item :label="t('releaseDiff.max_commits')">
              <el-tooltip
                :content="t('releaseDiff.max_commits_help')"
                placement="top"
                :show-after="100"
              >
                <el-input-number v-model="maxCommits" :min="1" :max="5000" style="width: 100%" />
              </el-tooltip>
            </el-form-item>
          </el-col>
        </el-row>
      </el-form>

      <div class="refs-hint">
        <ContentLoader
          v-if="refsLoading"
          inline
          :label="t('releaseDiff.ref_loading')"
        />
        <span v-else-if="refsFailed" class="refs-hint-warning">
          {{ t('releaseDiff.ref_suggestions_failed') }}
        </span>
        <span v-else-if="refCount">
          {{
            t('releaseDiff.ref_suggestions_loaded', {
              tags: refs.tags.length,
              branches: refs.branches.length,
            })
          }}
        </span>
        <span v-else>{{ t('releaseDiff.ref_suggestions_hint') }}</span>
        <span v-if="refsLoadedAt" class="refs-fetched-at">
          {{ t('releaseDiff.refs_fetched_at', { time: refsLoadedAt }) }}
        </span>
        <el-button
          link
          type="primary"
          :loading="refsLoading"
          :disabled="!selectedProjectKey || !selectedRepositorySlug"
          @click="loadRefs(true)"
        >
          {{ t('releaseDiff.refresh_refs') }}
        </el-button>
      </div>
      </div>
    </el-card>

    <!-- ================= Tools (left: compare, right: check) ================= -->
    <el-row :gutter="16" class="tool-sections">
    <el-col :xs="24" :lg="12">
    <!-- ================= Compare two releases ================= -->
    <div ref="compareSection" class="tool-section">
      <el-card shadow="never">
        <template #header>
          <div class="section-header">
            <div>
              <h3>
                <el-tag size="small" round type="primary">1</el-tag>
                {{ t('releaseDiff.tab_compare') }}
              </h3>
              <p class="subtitle">{{ t('releaseDiff.compare_help') }}</p>
            </div>
          </div>
        </template>

        <el-form :model="compareForm" label-width="180px">
          <el-row :gutter="16" class="refs-row">
            <!-- Half the card each, at every width: the two refs are one comparison
                 read in two directions, so giving each of them a line of its own
                 would split one comparison into two unrelated fields. -->
            <el-col :span="12">
              <el-form-item :label="t('releaseDiff.missing_source_ref')" required>
                <el-autocomplete
                  v-model="compareForm.source_ref"
                  :fetch-suggestions="queryRefs"
                  :placeholder="t('releaseDiff.missing_source_placeholder')"
                  clearable
                  trigger-on-focus
                  style="width: 100%"
                >
                  <template #default="{ item }">
                    <div class="ref-option">
                      <span>{{ item.value }}</span>
                      <el-tag size="small" effect="plain" type="info">
                        {{ refTypeLabel(item.type) }}
                      </el-tag>
                    </div>
                  </template>
                </el-autocomplete>
              </el-form-item>
            </el-col>
            <!-- The button that turns the comparison around sits between the two refs
                 without taking a column of its own: it is lifted out of the layout and
                 set down in the empty lead-in the target label leaves inside its own
                 180px box, so neither field is pushed aside. -->
            <div class="swap-anchor">
              <el-button
                circle
                class="swap-refs"
                data-test="swap-refs"
                :icon="Switch"
                :disabled="!canSwapRefs"
                @click="swapRefs"
              />
            </div>
            <el-col :span="12">
              <el-form-item :label="t('releaseDiff.missing_target_ref')" required>
                <el-autocomplete
                  v-model="compareForm.target_ref"
                  :fetch-suggestions="queryRefs"
                  :placeholder="t('releaseDiff.missing_target_placeholder')"
                  clearable
                  trigger-on-focus
                  style="width: 100%"
                >
                  <template #default="{ item }">
                    <div class="ref-option">
                      <span>{{ item.value }}</span>
                      <el-tag size="small" effect="plain" type="info">
                        {{ refTypeLabel(item.type) }}
                      </el-tag>
                    </div>
                  </template>
                </el-autocomplete>
              </el-form-item>
            </el-col>
          </el-row>

          <el-row :gutter="16">
            <el-col :xs="24" :md="24">
              <el-form-item :label="t('releaseDiff.missing_baseline_ref')">
                <div class="baseline-field">
                  <el-autocomplete
                    v-model="compareForm.baseline_ref"
                    :fetch-suggestions="queryRefs"
                    :placeholder="t('releaseDiff.missing_baseline_placeholder')"
                    clearable
                    trigger-on-focus
                    class="baseline-input"
                  >
                    <template #default="{ item }">
                      <div class="ref-option">
                        <span>{{ item.value }}</span>
                        <el-tag size="small" effect="plain" type="info">
                          {{ refTypeLabel(item.type) }}
                        </el-tag>
                      </div>
                    </template>
                  </el-autocomplete>
                  <!-- the hint explains the field, so it belongs to the field: next
                       to the input on one line instead of a block underneath it -->
                  <span class="baseline-hint">
                    {{ t('releaseDiff.baseline_field_help') }}
                  </span>
                </div>
              </el-form-item>
            </el-col>
          </el-row>

          <div class="actions">
            <el-checkbox v-model="includeCommits">
              {{ t('releaseDiff.include_commits') }}
            </el-checkbox>
            <el-button type="primary" :loading="compareLoading" @click="runCompare">
              {{ t('releaseDiff.run_compare') }}
            </el-button>
            <el-button @click="resetCompare">{{ t('releaseDiff.reset') }}</el-button>
          </div>
        </el-form>

        <div v-if="compareResult" class="result-block">
          <el-alert
            :type="compareAlertType"
            :title="compareStatusText"
            :closable="false"
            show-icon
            class="status-alert"
          />
          <el-alert
            v-if="compareResult.verdict === 'inconclusive'"
            type="warning"
            show-icon
            :closable="false"
            class="status-alert"
            :title="t('releaseDiff.inconclusive_title')"
            :description="
              t('releaseDiff.inconclusive_help', {
                limit: compareResult.scan_limit,
                count: compareResult.missing_count,
              })
            "
          />
          <el-alert
            v-if="compareResult.narrowed"
            type="info"
            :closable="false"
            class="status-alert"
            :title="
              t('releaseDiff.missing_baseline_used', {
                ref: compareResult.baseline_ref,
                filtered: compareResult.filtered_by_baseline_count,
              })
            "
          />

          <div class="report-actions">
            <el-button size="small" :icon="Download" @click="exportReport('compare')">
              {{ t('releaseDiff.report_export_html') }}
            </el-button>
            <el-dropdown trigger="click" @command="(command: string) => captureReport(compareSection, 'release-compare', command)">
              <el-button size="small" :icon="Camera">
                {{ t('releaseDiff.screenshot') }}
              </el-button>
              <template #dropdown>
                <el-dropdown-menu>
                  <el-dropdown-item command="download">
                    {{ t('releaseDiff.screenshot_download') }}
                  </el-dropdown-item>
                  <el-dropdown-item command="copy">
                    {{ t('releaseDiff.screenshot_copy') }}
                  </el-dropdown-item>
                  <el-dropdown-item v-if="shareSupported" command="share">
                    {{ t('releaseDiff.screenshot_share') }}
                  </el-dropdown-item>
                </el-dropdown-menu>
              </template>
            </el-dropdown>
          </div>

          <button
            v-if="compareResult.missing_commits.length"
            ref="handoffStrip"
            type="button"
            class="result-handoff"
            :class="{ 'is-delivered': handoffDelivered }"
            @click="sendMissingToCheck"
          >
            <span class="result-handoff-count">
              {{
                commitCountLabel(compareResult.missing_count, !compareResult.scan_complete)
              }}
            </span>
            <span class="result-handoff-text">
              {{ t('releaseDiff.handoff_to_check') }}
            </span>
            <span class="result-handoff-arrow" aria-hidden="true">
              <el-icon>
                <ArrowRight v-if="!handoffDelivered" />
                <CircleCheck v-else />
              </el-icon>
            </span>
          </button>

          <div class="scope-used">
            <el-tag size="small" type="info">
              {{ t('releaseDiff.missing_baseline_ref') }}:
              {{ compareResult.baseline_ref || t('releaseDiff.baseline_none_applied') }}
            </el-tag>
          </div>

          <el-row :gutter="16" class="stat-row">
            <el-col :xs="12" :md="8">
              <div class="stat-card danger">
                <span class="stat-value">
                  {{ commitCountLabel(compareResult.missing_count, !compareResult.scan_complete) }}
                </span>
                <span class="stat-label">{{ t('releaseDiff.missing_count') }}</span>
              </div>
            </el-col>
            <el-col :xs="12" :md="8">
              <div class="stat-card success">
                <span class="stat-value">
                  {{ commitCountLabel(compareResult.added_count, !compareResult.added_complete) }}
                </span>
                <span class="stat-label">{{ t('releaseDiff.added_count') }}</span>
              </div>
            </el-col>
            <el-col :xs="12" :md="8">
              <div class="stat-card">
                <span class="stat-value">{{ compareResult.filtered_by_baseline_count ?? 0 }}</span>
                <span class="stat-label">{{ t('releaseDiff.filtered_by_baseline_count') }}</span>
              </div>
            </el-col>
          </el-row>

          <el-collapse v-model="openSections">
            <el-collapse-item name="missing">
              <template #title>
                <span class="collapse-title">
                  <span class="collapse-title-missing">
                    {{ t('releaseDiff.missing_commits_title') }}
                  </span>
                  <el-tag
                    :type="compareResult.missing_commits.length ? 'danger' : 'info'"
                    size="small"
                    round
                    effect="dark"
                  >
                    {{ compareResult.missing_commits.length }}
                  </el-tag>
                </span>
              </template>
              <commit-table :commits="compareResult.missing_commits" />
            </el-collapse-item>
            <el-collapse-item
              :title="`${t('releaseDiff.added_commits_title')} (${compareResult.added_commits.length})`"
              name="added"
            >
              <commit-table :commits="compareResult.added_commits" />
            </el-collapse-item>
          </el-collapse>

          <p v-if="compareResult.rendered_truncated" class="scope-preview">
            {{
              t('releaseDiff.missing_render_truncated', {
                rendered:
                  compareResult.missing_commits.length + compareResult.added_commits.length,
                count: compareResult.missing_count + compareResult.added_count,
              })
            }}
          </p>
        </div>

        <el-empty v-else :description="t('releaseDiff.empty_result')" />
        </el-card>
      </div>
    </el-col>

    <el-col :xs="24" :lg="12">
    <!-- ================= Check commits ================= -->
    <div ref="checkSection" class="tool-section">
      <el-card shadow="never">
        <template #header>
          <div class="section-header">
            <div>
              <h3>
                <el-tag size="small" round type="primary">2</el-tag>
                {{ t('releaseDiff.tab_check') }}
              </h3>
              <p class="subtitle">{{ t('releaseDiff.check_help') }}</p>
            </div>
          </div>
        </template>

        <el-form :model="checkForm" label-width="180px">
          <el-row :gutter="16">
            <el-col :xs="24">
              <el-form-item :label="t('releaseDiff.target_release_ref')" required>
                <el-autocomplete
                  v-model="checkForm.target_release_ref"
                  :fetch-suggestions="queryRefs"
                  :placeholder="t('releaseDiff.ref_placeholder')"
                  clearable
                  trigger-on-focus
                  style="width: 100%"
                >
                  <template #default="{ item }">
                    <div class="ref-option">
                      <span>{{ item.value }}</span>
                      <el-tag size="small" effect="plain" type="info">
                        {{ refTypeLabel(item.type) }}
                      </el-tag>
                    </div>
                  </template>
                </el-autocomplete>
              </el-form-item>
            </el-col>
          </el-row>

          <div class="scope-block">
            <el-switch v-model="checkScopeEnabled" size="small" @change="onCheckScopeToggle" />
            <span class="scope-title">{{ t('releaseDiff.scope_toggle') }}</span>
            <el-tooltip :content="t('releaseDiff.scope_help')" placement="top" :show-after="100">
              <el-icon class="help-icon"><QuestionFilled /></el-icon>
            </el-tooltip>
          </div>

          <el-row v-if="checkScopeEnabled" :gutter="16">
            <el-col :xs="24">
              <el-form-item :label="t('releaseDiff.target_release_base_ref')">
                <el-autocomplete
                  v-model="checkForm.target_release_base_ref"
                  :fetch-suggestions="queryRefs"
                  :placeholder="t('releaseDiff.base_ref_placeholder')"
                  clearable
                  trigger-on-focus
                  style="width: 100%"
                >
                  <template #default="{ item }">
                    <div class="ref-option">
                      <span>{{ item.value }}</span>
                      <el-tag size="small" effect="plain" type="info">
                        {{ refTypeLabel(item.type) }}
                      </el-tag>
                    </div>
                  </template>
                </el-autocomplete>
              </el-form-item>
              <div class="scope-preview">
                {{ t('releaseDiff.scope_of') }} {{ t('releaseDiff.target_release_ref') }}:
                <code>{{ scopeText(checkForm.target_release_base_ref, checkForm.target_release_ref) }}</code>
              </div>
            </el-col>
          </el-row>

          <el-form-item :label="t('releaseDiff.commits_input')" required>
            <el-input
              v-model="commitsInput"
              type="textarea"
              :rows="6"
              :placeholder="t('releaseDiff.commits_placeholder')"
            />
          </el-form-item>

          <div class="actions">
            <el-button type="primary" :loading="checkLoading" @click="runCheck">
              {{ t('releaseDiff.run_check') }}
            </el-button>
            <el-button @click="resetCheck">{{ t('releaseDiff.reset') }}</el-button>
          </div>
        </el-form>

        <div v-if="checkResult" class="result-block">
          <el-alert
            :type="checkResult.all_included ? 'success' : 'error'"
            :title="
              checkResult.all_included
                ? t('releaseDiff.status_included')
                : t('releaseDiff.status_missing_in_release')
            "
            :closable="false"
            show-icon
            class="status-alert"
          />
          <el-alert
            v-if="checkResult.truncated"
            type="warning"
            show-icon
            :title="t('releaseDiff.check_truncated_title')"
            :description="t('releaseDiff.check_truncated_note')"
            :closable="false"
            class="status-alert"
          />

          <div class="report-actions">
            <el-button size="small" :icon="Download" @click="exportReport('check')">
              {{ t('releaseDiff.report_export_html') }}
            </el-button>
            <el-dropdown trigger="click" @command="(command: string) => captureReport(checkSection, 'release-check', command)">
              <el-button size="small" :icon="Camera">
                {{ t('releaseDiff.screenshot') }}
              </el-button>
              <template #dropdown>
                <el-dropdown-menu>
                  <el-dropdown-item command="download">
                    {{ t('releaseDiff.screenshot_download') }}
                  </el-dropdown-item>
                  <el-dropdown-item command="copy">
                    {{ t('releaseDiff.screenshot_copy') }}
                  </el-dropdown-item>
                  <el-dropdown-item v-if="shareSupported" command="share">
                    {{ t('releaseDiff.screenshot_share') }}
                  </el-dropdown-item>
                </el-dropdown-menu>
              </template>
            </el-dropdown>
          </div>

          <el-row :gutter="16" class="stat-row">
            <el-col :xs="12" :md="6">
              <div class="stat-card">
                <span class="stat-value">{{ checkResult.summary.requested ?? 0 }}</span>
                <span class="stat-label">{{ t('releaseDiff.requested') }}</span>
              </div>
            </el-col>
            <el-col :xs="12" :md="6">
              <div class="stat-card success">
                <span class="stat-value">{{ checkResult.summary.included_count ?? 0 }}</span>
                <span class="stat-label">{{ t('releaseDiff.included_count') }}</span>
              </div>
            </el-col>
            <el-col :xs="12" :md="6">
              <div class="stat-card danger">
                <span class="stat-value">{{ checkResult.summary.missing_count ?? 0 }}</span>
                <span class="stat-label">{{ t('releaseDiff.missing_count') }}</span>
              </div>
            </el-col>
            <el-col :xs="12" :md="6">
              <div class="stat-card">
                <span class="stat-value">{{ checkResult.summary.release_commit_count ?? 0 }}</span>
                <span class="stat-label">{{ t('releaseDiff.release_commit_count') }}</span>
              </div>
            </el-col>
          </el-row>

          <el-table
            :data="checkResult.results"
            :row-class-name="checkRowClass"
            stripe
            style="width: 100%"
          >
            <el-table-column :label="t('releaseDiff.col_commit')" min-width="220">
              <template #default="{ row }">
                <!-- a button, so the copy affordance is keyboard-reachable -->
                <button
                  type="button"
                  class="commit-sha"
                  @click="copySha(row.matched_id || row.commit)"
                >
                  {{ row.matched_id || row.commit }}
                </button>
              </template>
            </el-table-column>
            <el-table-column :label="t('releaseDiff.col_status')" width="140">
              <template #default="{ row }">
                <el-tag :type="row.included ? 'success' : 'danger'" size="small">
                  {{
                    row.included ? t('releaseDiff.result_included') : t('releaseDiff.result_missing')
                  }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column :label="t('releaseDiff.col_author')" width="180">
              <template #default="{ row }">
                {{ row.commit_info?.author_name || '-' }}
              </template>
            </el-table-column>
            <el-table-column :label="t('releaseDiff.col_date')" width="180">
              <template #default="{ row }">
                {{ formatTimestamp(row.commit_info?.author_timestamp) }}
              </template>
            </el-table-column>
            <el-table-column :label="t('releaseDiff.col_message')" min-width="260">
              <template #default="{ row }">
                <!-- JIRA ticket keys of the subject link to the configured JIRA -->
                <template
                  v-for="(segment, index) in messageSegments(row.commit_info?.message)"
                  :key="index"
                >
                  <a
                    v-if="segment.url"
                    class="commit-ticket"
                    :href="segment.url"
                    target="_blank"
                    rel="noopener"
                  >
                    {{ segment.text }}
                  </a>
                  <span v-else>{{ segment.text }}</span>
                </template>
              </template>
            </el-table-column>
          </el-table>
        </div>

        <el-empty v-else :description="t('releaseDiff.empty_result')" />
      </el-card>
    </div>
    </el-col>


    </el-row>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import {
  ArrowDown,
  ArrowRight,
  Camera,
  CircleCheck,
  Download,
  QuestionFilled,
  Switch,
} from '@element-plus/icons-vue'
import dayjs from 'dayjs'
import CommitTable from '@/components/release/CommitTable.vue'
import ContentLoader from '@/components/common/ContentLoader.vue'
import { useJira } from '@/composables/useJira'
import { jiraTicketSegments } from '@/utils/jira'
import { copyTextToClipboard } from '@/utils/export/markdown'
import { projectsApi } from '@/api/projects'
import type { CloudWorkspaceOption, ProjectSummary, RepositorySummary } from '@/api/projects'
import {
  buildReleaseReportHtml,
  downloadReleaseReport,
  releaseReportFilename,
  type ReleaseReportKind,
} from '@/utils/export/releaseReport'
import {
  canShareImage,
  captureElementToPng,
  copyPngToClipboard,
  downloadDataUrl,
  screenshotFilename,
  sharePng,
} from '@/utils/screenshot'
import {
  releaseDiffApi,
  type ReleaseCommitCheckResponse,
  type ReleaseCompareResponse,
} from '@/api/releaseDiff'

const { t } = useI18n()

const REF_SUGGESTION_LIMIT = 50
const REFS_DEBOUNCE_MS = 400

interface RefSuggestion {
  value: string
  type: 'tag' | 'branch'
}

const projects = ref<ProjectSummary[]>([])
const repositories = ref<RepositorySummary[]>([])
const projectsLoading = ref(false)
const repositoriesLoading = ref(false)
const cloudWorkspaces = ref<CloudWorkspaceOption[]>([])
const workspacesLoading = ref(false)
const workspacesLoaded = ref(false)

const refs = ref<{ tags: string[]; branches: string[] }>({ tags: [], branches: [] })
const refsLoading = ref(false)
const refsFailed = ref(false)
const refsLoadedAt = ref('')

const compareSection = ref<HTMLElement | null>(null)
const checkSection = ref<HTMLElement | null>(null)
const handoffStrip = ref<HTMLElement | null>(null)
const handoffDelivered = ref(false)
// The mark on the receiving card is temporary: one look, not a sticky note
let handoffTimer = 0
const compareLoading = ref(false)
const checkLoading = ref(false)
const checkScopeEnabled = ref(false)
const includeCommits = ref(true)
const maxCommits = ref(1000)
const openSections = ref<string[]>(['missing', 'added'])
// The coordinate panel is open on arrival: it is what a first visit fills in
const coordinatesOpen = ref(true)

const repo = ref({
  project_key: '' as string,
  repository_slug: '' as string,
  git_provider: null as string | null,
  // Bitbucket Cloud only: workspace holding the repository
  workspace_slug: '' as string,
})

// One comparison, one vocabulary: source / target / baseline
const compareForm = ref({
  source_ref: '',
  target_ref: '',
  baseline_ref: '',
})

const checkForm = ref({
  target_release_ref: '',
  target_release_base_ref: '',
})

const commitsInput = ref('')
const compareResult = ref<ReleaseCompareResponse | null>(null)
const checkResult = ref<ReleaseCommitCheckResponse | null>(null)

const route = useRoute()
const router = useRouter()

// Report / screenshot sharing
const shareSupported = canShareImage()
// JIRA link settings drive the ticket links of the commit messages and the report
const { jiraSettings, loadJiraSettings } = useJira()
const hasAnyResult = computed(() => Boolean(compareResult.value || checkResult.value))
const reportContext = computed(() => ({
  project_key: selectedProjectKey.value,
  repository_slug: selectedRepositorySlug.value,
  // derived rather than chosen, and kept in the report because it was read under it
  git_provider: repo.value.git_provider || undefined,
  workspace_slug: selectedWorkspaceSlug.value || undefined,
  project_url: selectedProjectUrl.value,
  repository_url: selectedRepositoryUrl.value,
  // The exported report links the JIRA ticket keys like the tables do
  jira: jiraSettings.value,
}))
const bothSections = computed(() => document.querySelector<HTMLElement>('.tool-sections'))

// The verdict decides the colour: an inconclusive scan must never look like a pass.
const compareAlertType = computed<'success' | 'error' | 'warning' | 'info'>(() => {
  const result = compareResult.value
  if (!result) return 'info'
  if (result.verdict === 'inconclusive') return 'warning'
  return result.verdict === 'contained' ? 'success' : 'error'
})

const compareStatusText = computed(() => {
  const result = compareResult.value
  if (!result) return ''
  if (result.verdict === 'inconclusive') return t('releaseDiff.status_inconclusive')
  if (result.verdict === 'contained') {
    return result.source_ref === result.target_ref
      ? t('releaseDiff.status_identical')
      : t('releaseDiff.missing_contained', {
          source: result.source_ref,
          target: result.target_ref,
        })
  }
  return t('releaseDiff.missing_found', {
    count: result.missing_count,
    source: result.source_ref,
    target: result.target_ref,
  })
})

// el-select emits undefined when cleared - always work with trimmed strings
const selectedProjectKey = computed(() => (repo.value.project_key ?? '').trim())
const selectedRepositorySlug = computed(() => (repo.value.repository_slug ?? '').trim())

// Bitbucket Cloud addresses repositories by workspace; other providers use the project key.
const isCloudProvider = computed(() => repo.value.git_provider === 'bitbucket_cloud')
const selectedWorkspaceSlug = computed(() =>
  isCloudProvider.value ? (repo.value.workspace_slug ?? '').trim() : '',
)

// URLs of the selected coordinates - emitted in the exported HTML report
const selectedProjectUrl = computed(
  () =>
    projects.value.find((project) => project.project_key === selectedProjectKey.value)
      ?.project_url || undefined,
)
const selectedRepositoryUrl = computed(
  () =>
    repositories.value.find((item) => item.repository_slug === selectedRepositorySlug.value)
      ?.repository_url || undefined,
)

// Projects often use the same string for key and name - only show the name as
// secondary text when it adds information. The comparison ignores case so a key
// like `ai` with name `AI` renders as "ai" instead of "aiAI".
function secondaryName(value: string, name?: string | null): string | undefined {
  const trimmed = (name ?? '').trim()
  if (!trimmed) {
    return undefined
  }
  return trimmed.toLowerCase() === (value ?? '').trim().toLowerCase() ? undefined : trimmed
}

// Release refs are suggested from the repository tags / branches, but any ref
// (tag, branch or commit sha) can still be typed manually.
const refOptions = computed<RefSuggestion[]>(() => [
  ...refs.value.tags.map((name) => ({ value: name, type: 'tag' as const })),
  ...refs.value.branches.map((name) => ({ value: name, type: 'branch' as const })),
])

const refCount = computed(() => refs.value.tags.length + refs.value.branches.length)

// Missing commits are tinted red in the check result table so they stand out
function checkRowClass({ row }: { row: { included: boolean } }): string {
  return row.included ? '' : 'row-missing'
}

// Commit sets are a bounded preview of a release, so mark the counts as "at least"
function commitCountLabel(count: number, truncated?: boolean): string {
  return truncated ? `≥${count}` : String(count)
}

function refTypeLabel(type: string): string {
  return type === 'tag' ? t('releaseDiff.ref_type_tag') : t('releaseDiff.ref_type_branch')
}

function queryRefs(query: string, cb: (suggestions: RefSuggestion[]) => void) {
  const keyword = (query ?? '').trim().toLowerCase()
  const matched = keyword
    ? refOptions.value.filter((option) => option.value.toLowerCase().includes(keyword))
    : refOptions.value
  cb(matched.slice(0, REF_SUGGESTION_LIMIT))
}

/**
 * Whether a typed ref is one the repository reports.
 *
 * The field suggests from the repository's whole listing, so a tag or branch it
 * never names is a typo rather than a release. A commit sha stays accepted: it
 * addresses a revision the listing has no name for, and the provider answers for
 * it either way. With no listing in hand there is nothing to check against, and
 * refusing a ref then would refuse a comparison the provider could answer.
 */
function isKnownRef(ref: string): boolean {
  const name = (ref ?? '').trim()
  if (!name) return false
  if (/^[0-9a-f]{7,40}$/i.test(name)) return true
  if (!refOptions.value.length) return true
  return refOptions.value.some((option) => option.value === name)
}

async function loadProjects() {
  projectsLoading.value = true
  try {
    projects.value = await projectsApi.getAllProjects()
  } catch {
    ElMessage.error(t('releaseDiff.load_projects_failed'))
  } finally {
    projectsLoading.value = false
  }
}

// Workspace suggestions come from the backend (BITBUCKET_CLOUD_WORKSPACES, the Cloud
// API and the workspaces already synced locally). Any other slug stays typeable.
async function loadCloudWorkspaces() {
  workspacesLoading.value = true
  try {
    cloudWorkspaces.value = await projectsApi.getCloudWorkspaces()
  } catch {
    cloudWorkspaces.value = []
  } finally {
    workspacesLoading.value = false
    workspacesLoaded.value = true
  }
}

// Bitbucket Cloud needs a workspace to address the repository: offer the known
// ones, and pre-select it when there is exactly one candidate.
async function ensureWorkspaceSuggestions() {
  if (!workspacesLoaded.value) {
    await loadCloudWorkspaces()
  }
  if (!repo.value.workspace_slug && cloudWorkspaces.value.length === 1) {
    repo.value.workspace_slug = cloudWorkspaces.value[0].slug
  }
}

async function loadRepositories(projectKey: string) {
  repositories.value = []
  if (!projectKey) {
    return
  }

  repositoriesLoading.value = true
  try {
    repositories.value = await projectsApi.getProjectRepositories(projectKey)
  } catch {
    ElMessage.error(t('releaseDiff.load_repositories_failed'))
  } finally {
    repositoriesLoading.value = false
  }
}

/**
 * Load the tag / branch suggestions.
 *
 * ``force`` is used by the Refresh action: it asks the backend to bypass its
 * Redis cache so tags created on the git side show up immediately. The automatic
 * loads (repository / provider change) use the cache to stay fast.
 */
async function loadRefs(force = false) {
  if (!selectedProjectKey.value || !selectedRepositorySlug.value) {
    refs.value = { tags: [], branches: [] }
    refsFailed.value = false
    return
  }

  refsLoading.value = true
  try {
    // No `limit`: the API answers with the repository's whole listing (up to its
    // safety ceiling), so a ref the reader came for is one a suggestion can name.
    const response = await releaseDiffApi.listRefs({
      ...basePayload(),
      refresh: force,
    })
    refs.value = {
      tags: response.tags ?? [],
      branches: response.branches ?? [],
    }
    refsFailed.value = false
    refsLoadedAt.value = dayjs().format('HH:mm:ss')
    if (force) {
      ElMessage.success(t('releaseDiff.refs_refreshed'))
    }
  } catch {
    refs.value = { tags: [], branches: [] }
    refsFailed.value = true
  } finally {
    refsLoading.value = false
  }
}

let refsTimer: ReturnType<typeof setTimeout> | undefined

watch(
  () => [
    selectedProjectKey.value,
    selectedRepositorySlug.value,
    repo.value.git_provider,
    selectedWorkspaceSlug.value,
  ],
  () => {
    refs.value = { tags: [], branches: [] }
    refsFailed.value = false
    clearTimeout(refsTimer)
    refsTimer = setTimeout(() => void loadRefs(), REFS_DEBOUNCE_MS)
  },
)

watch(
  () => repo.value.project_key,
  async (projectKey) => {
    const key = (projectKey || '').trim()
    const project = projects.value.find((item) => item.project_key === key)

    repo.value.repository_slug = ''
    repo.value.git_provider = project?.git_provider || null

    // Unknown project keys (typed manually) have no local repository catalog
    repositories.value = []
    if (project) {
      await loadRepositories(key)
    }
    if (isCloudProvider.value) {
      void ensureWorkspaceSuggestions()
    }
  },
)

// Switching the provider by hand (instead of via the project catalog) must offer
// the Cloud workspaces too.
watch(isCloudProvider, (isCloud) => {
  if (isCloud) {
    void ensureWorkspaceSuggestions()
  }
})

onMounted(async () => {
  void loadJiraSettings()
  await loadProjects()
  await applyUrlState()
})

function basePayload() {
  return {
    project_key: selectedProjectKey.value,
    repository_slug: selectedRepositorySlug.value,
    // derived rather than chosen: the registry decides where a repository lives, and
    // this stands only for one it says nothing about
    git_provider: repo.value.git_provider || undefined,
    workspace_slug: selectedWorkspaceSlug.value || undefined,
  }
}

function optionalRef(value: string): string | undefined {
  const trimmed = value.trim()
  return trimmed || undefined
}

// A base ref is the exclusive lower bound of a release: only commits
// reachable from the release ref but not from the base ref count as
// "belonging to that release". Without it the whole history is used.
function scopeText(baseRef: string | null | undefined, releaseRef: string): string {
  const base = (baseRef ?? '').trim()
  const release = (releaseRef ?? '').trim() || '?'
  return base ? `${base}..${release}` : t('releaseDiff.scope_full_history', { ref: release })
}

function onCheckScopeToggle(enabled: boolean) {
  if (!enabled) {
    checkForm.value.target_release_base_ref = ''
  }
}

function resetCompare() {
  compareForm.value = { source_ref: '', target_ref: '', baseline_ref: '' }
  compareResult.value = null
  syncUrlState()
}

function resetCheck() {
  checkForm.value = {
    target_release_ref: '',
    target_release_base_ref: '',
  }
  checkScopeEnabled.value = false
  commitsInput.value = ''
  checkResult.value = null
}

async function sendMissingToCheck() {
  const shas = (compareResult.value?.missing_commits ?? []).map((commit) => commit.id)
  if (shas.length === 0) {
    return
  }

  commitsInput.value = shas.join('\n')
  ElMessage.success(t('releaseDiff.sent_missing_to_check', { count: shas.length }))

  const landing = checkSection.value?.querySelector('textarea') ?? checkSection.value
  await flyMissingToken(shas.length, landing)
  markHandoffDelivered()
}

// The strip answers on its own element: a card lighting up across the page reads
// as a flash, while the icon and tint where the click happened reads as done
function markHandoffDelivered() {
  handoffDelivered.value = true
  window.clearTimeout(handoffTimer)
  handoffTimer = window.setTimeout(() => {
    handoffDelivered.value = false
  }, 1400)
}

function prefersReducedMotion(): boolean {
  return (
    typeof window.matchMedia === 'function' &&
    window.matchMedia('(prefers-reduced-motion: reduce)').matches
  )
}

// A sliver of the landing catches a token flying into almost nothing visible
function landingOnScreen(element: Element): boolean {
  const rect = element.getBoundingClientRect()
  const viewHeight = window.innerHeight || document.documentElement.clientHeight
  const viewWidth = window.innerWidth || document.documentElement.clientWidth
  const centerY = rect.top + rect.height / 2
  const centerX = rect.left + rect.width / 2
  return centerY > 0 && centerY < viewHeight && centerX > 0 && centerX < viewWidth
}

async function flyMissingToken(count: number, landing: Element | null) {
  // With the landing off screen there is nothing to fly into: the toast already
  // said where the shas went, and moving the page would read as a jump
  if (
    !landing ||
    !landingOnScreen(landing) ||
    !handoffStrip.value ||
    prefersReducedMotion() ||
    typeof Element.prototype.animate !== 'function'
  ) {
    return
  }

  const token = document.createElement('div')
  token.className = 'delivery-token'
  token.textContent = `${count} SHA`
  const from = handoffStrip.value.getBoundingClientRect()
  // Placed before it paints, so no frame can catch the token at the origin
  token.style.transform = `translate(${from.left}px, ${from.top}px)`
  document.body.appendChild(token)

  const to = landing.getBoundingClientRect()
  const endX = to.left + to.width / 2 - token.offsetWidth / 2
  const endY = to.top + to.height / 2 - token.offsetHeight / 2

  const flight = token.animate(
    [
      { transform: `translate(${from.left}px, ${from.top}px)`, opacity: 1 },
      {
        transform: `translate(${(from.left + endX) / 2}px, ${
          Math.min(from.top, endY) - 28
        }px) scale(1.08)`,
        opacity: 1,
        offset: 0.5,
      },
      { transform: `translate(${endX}px, ${endY}px) scale(0.55)`, opacity: 0.2 },
    ],
    { duration: 520, easing: 'cubic-bezier(0.22, 1, 0.36, 1)' },
  )

  try {
    await flight.finished
  } catch {
    // The flight was interrupted: the delivery itself already happened
  }
  token.remove()
}

onBeforeUnmount(() => {
  window.clearTimeout(handoffTimer)
  // A debounce that outlives the view fires a provider call for a component
  // that is gone, and writes to state nothing is rendering any more.
  clearTimeout(refsTimer)
})

// ------------------------------------------------------------------ #
// Reporting: standalone HTML report + screenshot sharing
// ------------------------------------------------------------------ #

function exportReport(kind: ReleaseReportKind) {
  const compare = kind === 'check' ? null : compareResult.value
  const check = kind === 'compare' ? null : checkResult.value

  if (!compare && !check) {
    ElMessage.warning(t('releaseDiff.report_needs_result'))
    return
  }

  try {
    const html = buildReleaseReportHtml({ context: reportContext.value, compare, check })
    downloadReleaseReport(html, releaseReportFilename(kind, reportContext.value))
    ElMessage.success(t('releaseDiff.report_exported'))
  } catch {
    ElMessage.error(t('releaseDiff.report_failed'))
  }
}

async function captureReport(
  target: HTMLElement | null,
  filenamePrefix: string,
  command: string,
) {
  let action = command

  try {
    const dataUrl = await captureElementToPng(target)
    if (!dataUrl) {
      ElMessage.warning(t('releaseDiff.screenshot_failed'))
      return
    }

    if (action === 'share') {
      // A cancelled share sheet must not fall through to a download
      const shared = await sharePng(
        dataUrl,
        screenshotFilename(filenamePrefix),
        t('releaseDiff.title'),
      )
      if (shared) {
        ElMessage.success(t('releaseDiff.screenshot_shared'))
        return
      }
      action = 'copy'
    }

    if (action === 'copy') {
      try {
        await copyPngToClipboard(dataUrl)
        ElMessage.success(t('releaseDiff.screenshot_copied'))
        return
      } catch {
        action = 'download'
      }
    }

    downloadDataUrl(dataUrl, screenshotFilename(filenamePrefix))
    ElMessage.success(t('releaseDiff.screenshot_downloaded'))
  } catch {
    ElMessage.error(t('releaseDiff.screenshot_failed'))
  }
}

/** There is a comparison to turn around only once both refs name one. */
const canSwapRefs = computed(() =>
  Boolean(compareForm.value.source_ref.trim() && compareForm.value.target_ref.trim()),
)

/**
 * Read the comparison the other way: what was the target becomes the source, and the
 * source becomes the target. An answer already on the page was read in the direction
 * that has just been turned around, so it is asked for again rather than left standing
 * for a comparison nobody made.
 */
function swapRefs() {
  const { source_ref, target_ref } = compareForm.value
  compareForm.value.source_ref = target_ref
  compareForm.value.target_ref = source_ref
  if (compareResult.value) void runCompare()
}

async function runCompare() {
  if (
    !selectedProjectKey.value ||
    !selectedRepositorySlug.value ||
    !compareForm.value.source_ref.trim() ||
    !compareForm.value.target_ref.trim()
  ) {
    ElMessage.warning(t('releaseDiff.validation_required'))
    return
  }

  const unknown = [
    compareForm.value.source_ref,
    compareForm.value.target_ref,
    compareForm.value.baseline_ref,
  ]
    .map((ref) => (ref ?? '').trim())
    .find((ref) => ref && !isKnownRef(ref))
  if (unknown) {
    ElMessage.warning(t('releaseDiff.validation_unknown_ref', { ref: unknown }))
    return
  }

  compareLoading.value = true
  try {
    const baseline = compareForm.value.baseline_ref.trim()
    compareResult.value = await releaseDiffApi.compare({
      ...basePayload(),
      source_ref: compareForm.value.source_ref.trim(),
      target_ref: compareForm.value.target_ref.trim(),
      // the field is the baseline: an empty one narrows nothing
      baseline_ref: baseline || undefined,
      include_commits: includeCommits.value,
    })
    syncUrlState()
  } catch {
    ElMessage.error(t('releaseDiff.compare_failed'))
  } finally {
    compareLoading.value = false
  }
}

async function runCheck() {
  const commits = commitsInput.value
    .split(/[\n,\s]+/)
    .map((item) => item.trim())
    .filter(Boolean)

  if (
    !selectedProjectKey.value ||
    !selectedRepositorySlug.value ||
    !checkForm.value.target_release_ref.trim() ||
    commits.length === 0
  ) {
    ElMessage.warning(t('releaseDiff.validation_commits_required'))
    return
  }

  if (!isKnownRef(checkForm.value.target_release_ref)) {
    ElMessage.warning(
      t('releaseDiff.validation_unknown_ref', { ref: checkForm.value.target_release_ref.trim() }),
    )
    return
  }

  checkLoading.value = true
  try {
    checkResult.value = await releaseDiffApi.check({
      ...basePayload(),
      target_release_ref: checkForm.value.target_release_ref.trim(),
      target_release_base_ref: checkScopeEnabled.value
        ? optionalRef(checkForm.value.target_release_base_ref)
        : undefined,
      commits,
      max_commits: maxCommits.value,
    })
  } catch {
    ElMessage.error(t('releaseDiff.check_failed'))
  } finally {
    checkLoading.value = false
  }
}


// ------------------------------------------------------------------ #
// URL state: the merge check is a routine, so a link reopens the same check
// ------------------------------------------------------------------ #

// Set while the selection a link carries is being written: the coordinate watcher
// must not clear what that link asked for
let restoringUrl = false

function readQueryValue(key: string): string {
  const value = route.query[key]
  return typeof value === 'string' ? value : ''
}

function syncUrlState() {
  const query: Record<string, string> = {}
  if (selectedProjectKey.value) query.project_key = selectedProjectKey.value
  if (selectedRepositorySlug.value) query.repository_slug = selectedRepositorySlug.value
  if (compareForm.value.source_ref.trim()) query.source = compareForm.value.source_ref.trim()
  if (compareForm.value.target_ref.trim()) query.target = compareForm.value.target_ref.trim()
  if (compareForm.value.baseline_ref.trim()) {
    query.baseline = compareForm.value.baseline_ref.trim()
  }
  void router.replace({ query })
}

async function applyUrlState() {
  restoringUrl = true
  try {
    const projectKey = readQueryValue('project_key')
    const repositorySlug = readQueryValue('repository_slug')

    if (projectKey) {
      repo.value.project_key = projectKey
      repo.value.repository_slug = repositorySlug
      // the project watcher clears the slug while it reloads the repository catalog
      await nextTick()
      repo.value.repository_slug = repositorySlug
    }

    compareForm.value.source_ref = readQueryValue('source')
    compareForm.value.target_ref = readQueryValue('target')
    compareForm.value.baseline_ref = readQueryValue('baseline')
  } finally {
    restoringUrl = false
  }
}

// The refs of one repository mean nothing in another: switch repository and both
// tools are cleared, rather than comparing a stale source / target / baseline in
// the repository that was just picked. The coordinates a link restored keep the
// selection the link carries.
watch(
  () => [selectedProjectKey.value, selectedRepositorySlug.value],
  () => {
    if (restoringUrl) return
    resetCompare()
    resetCheck()
  },
)

function formatTimestamp(value?: number | null): string {
  if (!value) return '-'
  return dayjs(value).format('YYYY-MM-DD HH:mm')
}

function firstLine(message?: string | null): string {
  if (!message) return '-'
  return message.split('\n')[0]
}

/** Subject split into text and JIRA ticket links (a single text segment without JIRA). */
function messageSegments(message?: string | null) {
  const segments = jiraTicketSegments(firstLine(message), jiraSettings.value)
  return segments.length > 0 ? segments : [{ text: '-' }]
}

async function copySha(value: string) {
  if (await copyTextToClipboard(value)) {
    ElMessage.success(t('releaseDiff.copied'))
  } else {
    // the clipboard was refused: show the text so it can be copied by hand
    ElMessage.info(value)
  }
}

</script>

<style scoped>
.releases-container {
  display: flex;
  flex-direction: column;
  gap: 16px;
  padding: 4px;
}

/* Compare (left) and check (right) share a row on wide screens, stack below 1200px */
.tool-sections {
  align-items: stretch;
}

.tool-section {
  height: 100%;
  scroll-margin-top: 16px;
}

.tool-section :deep(.el-card) {
  height: 100%;
}

.section-header h3 {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 0;
  font-size: 16px;
  font-weight: 600;
}

.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.card-header h2 {
  margin: 0;
  font-size: 20px;
  font-weight: 600;
}

/* Report actions and the fold share one rail on the right, vertically centred
   against the title */
.card-header-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
}

@media (max-width: 767px) {
  /* the rail drops under the title rather than squeezing it */
  .card-header-actions {
    flex-wrap: wrap;
    justify-content: flex-end;
  }
}

/* The chevron points at the closed panel once the body is folded away */
.panel-toggle :deep(.el-icon) {
  transition: transform 0.2s ease;
}

.panel-toggle.is-collapsed :deep(.el-icon) {
  transform: rotate(-90deg);
}

/* Folded away rather than unmounted: the repository that was picked stays
   picked, and the panel comes back exactly as it was left */
.panel-body.is-collapsed {
  display: none;
}

.subtitle {
  margin: 4px 0 0;
  color: var(--el-text-color-secondary);
  font-size: 13px;
}

.repo-form {
  margin-bottom: 8px;
}

.refs-hint {
  display: flex;
  align-items: center;
  gap: 8px;
  color: var(--el-text-color-secondary);
  font-size: 12px;
}

.refs-hint-warning {
  color: var(--el-color-warning);
}

.refs-fetched-at {
  color: var(--el-text-color-placeholder);
}

.ref-option {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

/* The baseline is optional, so its explanation sits next to it on the same line.
   The input keeps a width of its own: squeezed next to the hint it would cut the
   placeholder, and cut short of it the hint became a two-line block. */
.baseline-field {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px 12px;
}

.baseline-input {
  flex: 0 0 auto;
  width: 400px;
  max-width: 100%;
}

/*
 * The button that turns the comparison around. The two refs always share one line - they
 * are one comparison read in two directions - so the button takes no column of its own:
 * it is out of the layout and set down just right of the divider, in the empty lead-in
 * the target label leaves inside its own 180px box (form labels are right-aligned against
 * their input). That keeps it clear of the source input on one side and of the label text
 * on the other, while both fields keep exactly half of the card.
 */
.refs-row {
  position: relative;
}

.swap-anchor {
  position: absolute;
  /* the divider plus the target column's gutter padding: the button starts where that
     column's content does, and the 180px label box it opens onto is empty there because
     its text is pushed to the right */
  top: 0;
  left: calc(50% + 8px);
}

/* Explanatory text, not a label: same weight as the hints above the form */
.baseline-hint {
  flex: 1 1 240px;
  min-width: 0;
  color: var(--el-text-color-secondary);
  font-size: 12px;
  line-height: 1.4;
}

/* The handoff is a promise, not a button: it leads with the number of missing
   shas and names where they land. The arrow follows the card direction: beside
   on the wide layout, below once the cards stack */
.result-handoff {
  position: relative;
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  margin-bottom: 12px;
  padding: 10px 12px;
  border: 1px solid var(--el-color-danger-light-5);
  border-radius: 8px;
  background: var(--el-color-danger-light-9);
  color: var(--el-text-color-primary);
  font-size: 13px;
  text-align: left;
  cursor: pointer;
}

/* A new action should not have to shout twice: one pass, then it settles. The
   tint rides its own layer and only opacity moves, so nothing has to repaint */
.result-handoff::after {
  content: '';
  position: absolute;
  inset: 0;
  border-radius: inherit;
  background: var(--el-color-danger-light-8);
  opacity: 0;
  pointer-events: none;
  animation: handoff-attention 1.6s ease 1 both;
}

.result-handoff:hover,
.result-handoff:focus-visible {
  border-color: var(--el-color-danger);
  background: var(--el-color-danger-light-8);
}

.result-handoff-count {
  font-size: 15px;
  font-weight: 700;
  color: var(--el-color-danger);
}

.result-handoff-arrow {
  margin-left: auto;
  color: var(--el-color-danger);
}

/* Delivered: the strip answers where it was clicked, so no distant card has to
   light up to confirm the handoff */
.result-handoff.is-delivered,
.result-handoff.is-delivered:hover,
.result-handoff.is-delivered:focus-visible {
  border-color: var(--el-color-success-light-5);
  background: var(--el-color-success-light-9);
}

.result-handoff.is-delivered .result-handoff-count,
.result-handoff.is-delivered .result-handoff-arrow {
  color: var(--el-color-success);
}

@keyframes handoff-attention {
  0% {
    opacity: 0.5;
  }
  100% {
    opacity: 0;
  }
}

@media (max-width: 1199px) {
  .result-handoff-arrow {
    transform: rotate(90deg);
  }
}

/* The token that carries the shas: anchored to the viewport, gone on arrival */
.delivery-token {
  position: fixed;
  top: 0;
  left: 0;
  z-index: 2001;
  padding: 4px 10px;
  border: 1px solid var(--el-color-danger);
  border-radius: 999px;
  background: var(--el-bg-color);
  color: var(--el-color-danger);
  font-size: 12px;
  font-weight: 700;
  white-space: nowrap;
  pointer-events: none;
  will-change: transform, opacity;
}

@media (prefers-reduced-motion: reduce) {
  .result-handoff::after {
    animation: none;
  }
}

.report-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  margin-bottom: 12px;
}

.actions {
  display: flex;
  align-items: center;
  gap: 16px;
  margin-top: 8px;
}

.result-block {
  margin-top: 20px;
}

.status-alert {
  margin-bottom: 12px;
}

.stat-row {
  margin-bottom: 16px;
}

.stat-card {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
  padding: 12px 8px;
  border: 1px solid var(--el-border-color-light);
  border-radius: 8px;
  background: var(--el-fill-color-lighter);
}

.stat-card.success {
  border-color: var(--el-color-success-light-5);
  background: var(--el-color-success-light-9);
}

.stat-card.danger {
  border-color: var(--el-color-danger-light-3);
  border-left: 4px solid var(--el-color-danger);
  background: var(--el-color-danger-light-9);
}

/* Missing counts are the headline number of a broken release */
.stat-card.danger .stat-value {
  color: var(--el-color-danger);
}

/* Missing commit rows in the check result table */
:deep(.el-table .row-missing td.el-table__cell) {
  background: var(--el-color-danger-light-9);
}

.collapse-title {
  display: inline-flex;
  align-items: center;
  gap: 8px;
}

.collapse-title-missing {
  font-weight: 600;
  color: var(--el-color-danger);
}

.stat-value {
  font-size: 22px;
  font-weight: 700;
}

.stat-label {
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.commit-sha {
  font-family: 'SFMono-Regular', Consolas, 'Liberation Mono', monospace;
  font-size: 12px;
  color: var(--el-color-primary);
  cursor: pointer;
  /* it is a <button>: same look as the text it replaced, real target */
  background: none;
  border: none;
  padding: 2px 4px;
  margin: -2px -4px;
  font-weight: inherit;
  border-radius: 4px;
}

.commit-sha:hover {
  text-decoration: underline;
}

.commit-sha:focus-visible {
  outline: 2px solid var(--el-color-primary);
  outline-offset: 1px;
}

.commit-ticket {
  color: var(--el-color-primary);
  text-decoration: none;
}

.commit-ticket:hover {
  text-decoration: underline;
}

:deep(.el-select-dropdown__item) .option-key {
  font-weight: 600;
}

:deep(.el-select-dropdown__item) .option-name {
  margin-left: 8px;
  color: var(--el-text-color-secondary);
  font-size: 12px;
}

.scope-block {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 4px 0 12px;
}

.scope-title {
  font-size: 13px;
  font-weight: 600;
  color: var(--el-text-color-regular);
}

.help-icon {
  color: var(--el-text-color-secondary);
  cursor: help;
}

.scope-preview {
  margin: -6px 0 12px;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.scope-preview code {
  font-family: 'SFMono-Regular', Consolas, 'Liberation Mono', monospace;
  color: var(--el-color-primary);
}

.scope-used {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 12px;
}
</style>
