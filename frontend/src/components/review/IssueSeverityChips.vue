<template>
  <div v-if="stats.length" class="severity-chips">
    <el-tooltip
      v-for="stat in stats"
      :key="stat.severity"
      placement="top"
      effect="dark"
      :disabled="stat.issues.length === 0"
    >
      <template #content>
        <div class="critical-tooltip-item">
          <b :class="['severity-fullname', `severity-fullname-${stat.severity}`]">
            {{ severityFullName(stat.severity) }} ({{ stat.count }})
          </b>
        </div>
        <div v-for="(issue, idx) in stat.issues.slice(0, 3)" :key="idx" class="critical-tooltip-item">
          <b>{{ issue.file }}</b>
          <div>{{ issue.description }}</div>
        </div>
        <div v-if="stat.issues.length > 3" class="critical-tooltip-more">
          {{ t('reviews.severity_more_issues', { count: stat.issues.length - 3 }) }}
        </div>
      </template>
      <span :class="['severity-chip', `severity-chip-${stat.severity}`]">
        {{ stat.letter }}<span class="severity-chip-count">{{ stat.count }}</span>
      </span>
    </el-tooltip>
  </div>
  <span v-else class="severity-empty">{{ t('reviews.no_severity_issues') }}</span>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import type { AIReviewIssue } from '@/api/reviews'

const props = defineProps<{
  issues?: AIReviewIssue[] | null
}>()

const { t } = useI18n()

const SEVERITY_ORDER = ['critical', 'high', 'medium', 'low'] as const
const SEVERITY_LETTER: Record<string, string> = {
  critical: 'C',
  high: 'H',
  medium: 'M',
  low: 'L',
}

const stats = computed(() => {
  const issues = Array.isArray(props.issues) ? props.issues : []
  return SEVERITY_ORDER.map((severity) => {
    const matching = issues.filter(
      (issue: AIReviewIssue) => issue.severity?.toLowerCase() === severity
    )
    return {
      severity,
      letter: SEVERITY_LETTER[severity] ?? severity.charAt(0).toUpperCase(),
      count: matching.length,
      issues: matching,
    }
  }).filter((stat) => stat.count > 0)
})

const severityFullName = (severity: string): string => {
  const names: Record<string, string> = {
    critical: t('filters.critical', 'Critical'),
    high: t('filters.high', 'High'),
    medium: t('filters.medium', 'Medium'),
    low: t('filters.low', 'Low'),
  }
  return names[severity] ?? severity.charAt(0).toUpperCase() + severity.slice(1)
}
</script>

<style scoped>
.severity-empty {
  color: var(--el-text-color-secondary);
  font-size: 0.85rem;
}

/* The severity circles: one letter for the level, one number for how many
   issues carry it, and the level's own colour behind them - the same palette
   the AI review results panel paints its badges with. Two per line keeps the
   column narrow; the circle shape is what makes the letter read as a badge,
   not a word. */
.severity-chips {
  display: grid;
  grid-template-columns: repeat(2, max-content);
  justify-content: start;
  gap: 4px;
}

.severity-chip {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 1px;
  width: 24px;
  height: 24px;
  border-radius: 50%;
  font-size: 10px;
  font-weight: 700;
  line-height: 1;
  cursor: default;
  white-space: nowrap;
}

.severity-chip-count {
  font-weight: 500;
  opacity: 0.85;
}

/* The tooltip spells the level out in a badge that wears the very colours its
   circle wears: same border, same fill, same letter colour, so the popup and
   the column agree on what level they are talking about */
.severity-fullname {
  display: inline-block;
  padding: 2px 10px;
  border-radius: 10px;
  font-size: 12px;
  line-height: 1.4;
}

.severity-fullname-critical {
  background-color: #fee2e2;
  border: 1px solid #ef4444;
  color: #b91c1c;
}

.severity-fullname-high {
  background-color: #ffedd5;
  border: 1px solid #f97316;
  color: #c2410c;
}

.severity-fullname-medium {
  background-color: #fef9c3;
  border: 1px solid #eab308;
  color: #a16207;
}

.severity-fullname-low {
  background-color: #dbeafe;
  border: 1px solid #3b82f6;
  color: #1d4ed8;
}

.severity-chip-critical {
  background-color: #fee2e2;
  border: 1px solid #ef4444;
  color: #b91c1c;
}

.severity-chip-high {
  background-color: #ffedd5;
  border: 1px solid #f97316;
  color: #c2410c;
}

.severity-chip-medium {
  background-color: #fef9c3;
  border: 1px solid #eab308;
  color: #a16207;
}

.severity-chip-low {
  background-color: #dbeafe;
  border: 1px solid #3b82f6;
  color: #1d4ed8;
}

[data-theme='dark'] .severity-chip-critical {
  background-color: #7f1d1d;
  border-color: #fca5a5;
  color: #fecaca;
}

[data-theme='dark'] .severity-chip-high {
  background-color: #7c2d12;
  border-color: #fdba74;
  color: #fed7aa;
}

[data-theme='dark'] .severity-chip-medium {
  background-color: #713f12;
  border-color: #fde047;
  color: #fde68a;
}

[data-theme='dark'] .severity-chip-low {
  background-color: #1e3a8a;
  border-color: #60a5fa;
  color: #bfdbfe;
}

.critical-tooltip-item {
  max-width: 320px;
  white-space: normal;
  line-height: 1.4;
  margin-bottom: 6px;
}

.critical-tooltip-more {
  opacity: 0.8;
}
</style>
