<template>
  <ul class="password-rule-hints" aria-live="polite">
    <li
      v-for="item in statuses"
      :key="item.rule"
      class="password-rule-hint"
      :class="{ 'is-met': item.met, 'is-unmet': !item.met }"
    >
      <el-icon class="rule-icon">
        <CircleCheck v-if="item.met" />
        <CircleClose v-else />
      </el-icon>
      <span>{{ t(`auth.password_rules.${item.rule}`) }}</span>
    </li>
  </ul>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { CircleCheck, CircleClose } from '@element-plus/icons-vue'
import { passwordRuleStatuses } from '@/utils/passwordPolicy'

const props = defineProps<{
  password: string
}>()

const { t } = useI18n()

const statuses = computed(() => passwordRuleStatuses(props.password))
</script>

<style scoped>
.password-rule-hints {
  list-style: none;
  margin: 6px 0 0;
  padding: 0;
  width: 100%;
  display: grid;
  gap: 2px;
}

.password-rule-hint {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  line-height: 1.5;
  color: var(--el-text-color-secondary);
  transition: color 0.15s ease;
}

.password-rule-hint.is-met {
  color: var(--el-color-success);
}

.rule-icon {
  font-size: 13px;
  flex-shrink: 0;
}
</style>
