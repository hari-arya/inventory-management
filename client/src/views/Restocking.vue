<template>
  <div class="restocking">
    <div class="page-header">
      <h2>{{ t('restocking.title') }}</h2>
      <p>{{ t('restocking.description') }}</p>
    </div>

    <div v-if="loading" class="loading">{{ t('common.loading') }}</div>
    <div v-else-if="error" class="error">{{ error }}</div>
    <div v-else>
      <div class="card budget-card">
        <label class="budget-label" for="budget-slider">
          {{ t('restocking.budget') }}:
          <strong>{{ currencySymbol }}{{ budget.toLocaleString() }}</strong>
        </label>
        <input
          id="budget-slider"
          v-model.number="budget"
          type="range"
          min="0"
          max="500000"
          step="5000"
          class="budget-slider"
        />
      </div>

      <div class="stats-grid">
        <div class="stat-card info">
          <div class="stat-label">{{ t('restocking.orderTotal') }}</div>
          <div class="stat-value">{{ currencySymbol }}{{ orderTotal.toLocaleString() }}</div>
        </div>
        <div class="stat-card success">
          <div class="stat-label">{{ t('restocking.remaining') }}</div>
          <div class="stat-value">{{ currencySymbol }}{{ remainingBudget.toLocaleString() }}</div>
        </div>
        <div class="stat-card warning">
          <div class="stat-label">{{ t('restocking.leadTime') }}</div>
          <div class="stat-value">{{ t('restocking.days', { count: overallLeadTime }) }}</div>
        </div>
      </div>

      <div v-if="orderResult" class="success-message">
        {{ t('restocking.success', { number: orderResult.order_number, date: formatDate(orderResult.expected_delivery) }) }}
        <router-link to="/orders">{{ t('restocking.viewOrders') }}</router-link>
      </div>
      <div v-if="submitError" class="error">{{ submitError }}</div>

      <div class="card">
        <div class="card-header">
          <h3 class="card-title">{{ t('restocking.recommended') }} ({{ recommendations.length }})</h3>
          <button
            class="place-order-btn"
            :disabled="selectedItems.length === 0 || submitting"
            @click="placeOrder"
          >
            {{ submitting ? t('restocking.placing') : t('restocking.placeOrder') }}
          </button>
        </div>

        <div v-if="recommendations.length === 0" class="empty-state">
          {{ t('restocking.noRecommendations') }}
        </div>
        <div v-else class="table-container">
          <table>
            <thead>
              <tr>
                <th class="col-check"></th>
                <th>{{ t('restocking.sku') }}</th>
                <th>{{ t('restocking.item') }}</th>
                <th>{{ t('restocking.quantity') }}</th>
                <th>{{ t('restocking.unitCost') }}</th>
                <th>{{ t('restocking.lineTotal') }}</th>
                <th>{{ t('restocking.supplier') }}</th>
                <th>{{ t('restocking.leadTime') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="rec in recommendations" :key="rec.item_sku">
                <td class="col-check">
                  <input v-model="selectedSkus" type="checkbox" :value="rec.item_sku" />
                </td>
                <td><strong>{{ rec.item_sku }}</strong></td>
                <td>{{ rec.item_name }}</td>
                <td>{{ rec.quantity }}</td>
                <td>{{ currencySymbol }}{{ rec.unit_cost.toLocaleString() }}</td>
                <td><strong>{{ currencySymbol }}{{ rec.lineTotal.toLocaleString() }}</strong></td>
                <td>{{ rec.supplier }}</td>
                <td>{{ t('restocking.days', { count: rec.lead_time_days }) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>
  </div>
</template>

<script>
import { ref, computed, watch, onMounted } from 'vue'
import { api } from '../api'
import { useI18n } from '../composables/useI18n'

export default {
  name: 'Restocking',
  setup() {
    const { t, currentCurrency, currentLocale } = useI18n()

    const currencySymbol = computed(() => (currentCurrency.value === 'JPY' ? '¥' : '$'))

    const loading = ref(true)
    const error = ref(null)
    const forecasts = ref([])
    const budget = ref(100000)
    const selectedSkus = ref([])
    const submitting = ref(false)
    const submitError = ref(null)
    const orderResult = ref(null)

    // Recommendation rule:
    // 1. Candidates are items whose forecasted demand exceeds current demand.
    // 2. Sorted by gap (forecasted - current) descending; on equal gaps,
    //    'increasing' trend items come first.
    // 3. Order quantity = gap. Lines are added whole, in sorted order, while the
    //    running cost stays within budget. A line that does not fit is SKIPPED
    //    (not a stop condition), so cheaper lower-priority lines may still fit.
    const recommendations = computed(() => {
      const candidates = forecasts.value
        .filter(f => f.forecasted_demand > f.current_demand)
        .map(f => ({ ...f, quantity: f.forecasted_demand - f.current_demand }))
        .sort((a, b) => {
          if (b.quantity !== a.quantity) return b.quantity - a.quantity
          return (b.trend === 'increasing' ? 1 : 0) - (a.trend === 'increasing' ? 1 : 0)
        })

      const result = []
      let running = 0
      for (const c of candidates) {
        const lineTotal = c.quantity * c.unit_cost
        if (running + lineTotal <= budget.value) {
          running += lineTotal
          result.push({ ...c, lineTotal })
        }
      }
      return result
    })

    // Whenever the recommendations change (budget moved, data loaded) the
    // selection is reset to "all recommended lines ticked". Simple and always
    // consistent: no stale SKUs can remain selected.
    watch(recommendations, (recs) => {
      selectedSkus.value = recs.map(r => r.item_sku)
    }, { immediate: true })

    const selectedItems = computed(() =>
      recommendations.value.filter(r => selectedSkus.value.includes(r.item_sku))
    )

    const orderTotal = computed(() =>
      selectedItems.value.reduce((sum, r) => sum + r.lineTotal, 0)
    )

    const remainingBudget = computed(() => budget.value - orderTotal.value)

    // The order arrives when its slowest line arrives
    const overallLeadTime = computed(() =>
      selectedItems.value.reduce((max, r) => Math.max(max, r.lead_time_days), 0)
    )

    const formatDate = (dateString) => {
      const date = new Date(dateString)
      if (isNaN(date.getTime())) return dateString
      const locale = currentLocale.value === 'ja' ? 'ja-JP' : 'en-US'
      return date.toLocaleDateString(locale, { year: 'numeric', month: 'short', day: 'numeric' })
    }

    const loadForecasts = async () => {
      try {
        loading.value = true
        error.value = null
        forecasts.value = await api.getDemandForecasts()
      } catch (err) {
        error.value = 'Failed to load demand forecasts: ' + err.message
      } finally {
        loading.value = false
      }
    }

    const placeOrder = async () => {
      if (selectedItems.value.length === 0 || submitting.value) return
      submitting.value = true
      submitError.value = null
      orderResult.value = null
      try {
        orderResult.value = await api.createRestockOrder({
          items: selectedItems.value.map(r => ({ sku: r.item_sku, quantity: r.quantity })),
          budget: budget.value
        })
      } catch (err) {
        // Prefer the backend's 400 {detail} message over the generic axios one
        const detail = err.response && err.response.data && err.response.data.detail
        submitError.value = typeof detail === 'string' ? detail : (err.message || 'Failed to place order')
      } finally {
        submitting.value = false
      }
    }

    onMounted(loadForecasts)

    return {
      t,
      currencySymbol,
      loading,
      error,
      budget,
      selectedSkus,
      submitting,
      submitError,
      orderResult,
      recommendations,
      selectedItems,
      orderTotal,
      remainingBudget,
      overallLeadTime,
      formatDate,
      placeOrder
    }
  }
}
</script>

<style scoped>
.budget-card {
  padding: 1.5rem;
  margin-bottom: 1.5rem;
}

.budget-label {
  display: block;
  font-size: 0.875rem;
  color: #64748b;
  margin-bottom: 0.75rem;
}

.budget-label strong {
  color: #0f172a;
  font-size: 1.125rem;
}

.budget-slider {
  width: 100%;
}

.col-check {
  width: 40px;
}

.place-order-btn {
  background: #0f172a;
  color: white;
  border: none;
  border-radius: 6px;
  padding: 0.5rem 1.25rem;
  font-weight: 600;
  cursor: pointer;
}

.place-order-btn:disabled {
  background: #cbd5e1;
  cursor: not-allowed;
}

.success-message {
  background: #d1fae5;
  border: 1px solid #10b981;
  color: #065f46;
  border-radius: 8px;
  padding: 0.75rem 1rem;
  margin-bottom: 1rem;
}

.success-message a {
  margin-left: 0.75rem;
  color: #2563eb;
  font-weight: 600;
}

.empty-state {
  padding: 2rem;
  text-align: center;
  color: #64748b;
}
</style>
