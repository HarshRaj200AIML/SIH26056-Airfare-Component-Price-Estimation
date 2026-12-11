/**
 * Phase 19 test doubles.
 *
 * These mirror a real `/api/v1/explanations/predict` response for the canonical benchmark
 * itinerary (IndiGo, Delhi→Mumbai, 2.17 h, non-stop, 15 days left, Economy). The numbers are the
 * project's recorded Phase 3 values: estimate 3,390.58, baseline 21,047.50, positive total 944.20,
 * negative total −18,601.12, omitted remainder −1,910.28. They are used only as network doubles.
 */
import type {
  ExplanationAnswerResponse,
  PredictionExplanationResponse,
} from '../lib/api/types'
import { explanationResponse } from './fixtures'

export const PHASE19_DISCLAIMER =
  'These explanations describe how the trained model produced its estimate. They do not establish causal airline pricing decisions and do not represent live ticket prices.'

const LIMITATIONS = [
  'SHAP values explain the served model’s output for this row; they do not explain an airline’s pricing decision and are not causal effects.',
  'The training corpus has no departure date or booking timestamp, so weekday, month, season and holiday effects are not modelled.',
  'Conformal bounds describe empirical model error; they are not a guaranteed fare range.',
]

export const predictionExplanationResponse: PredictionExplanationResponse = {
  ...explanationResponse,
  request_id: 'a1b2c3d4e5f60718293a4b5c6d7e8f90',
  other_contributions_inr: -1910.28,
  contributions_omitted: 13,
  net_feature_effect_inr: -17656.92,
  feature_count_evaluated: 20,
  transformed_feature_count: 75,
  method: 'SHAP TreeExplainer (tree_path_dependent)',
  method_detail:
    "TreeExplainer evaluates every tree in the served RandomForestRegressor on the exact transformed row produced by the pipeline's preprocessing step. One-hot levels are summed back to their source input, so all 20 model features are covered exactly once.",
  shap_version: '0.54.1',
  reconciliation: {
    method: 'baseline + sum(contributions) + other_contributions_inr',
    reconstructed_fare: 3390.58,
    final_prediction: 3390.58,
    difference_inr: 0,
    tolerance_inr: 0.05,
    status: 'reconciled',
    within_tolerance: true,
    detail: 'The additive reconstruction equals the served point estimate.',
  },
  human: {
    summary:
      'Your estimated airfare is INR 3,390.58. The model started from a baseline of INR 21,047.50 and applied this itinerary’s feature effects to reach the estimate.',
    baseline_sentence:
      "The baseline is the model output before this row's feature attributions: INR 21,047.50. It is not a typical market fare or a minimum price.",
    strongest_influence:
      'The largest displayed effect was Class (input: Economy) at -INR 9,122.73.',
    bullets: [
      'Days left (input: 15) raised the estimate by about INR 944.20.',
      'Class (input: Economy) lowered the estimate by about INR 9,122.73.',
      'Duration minutes (input: 2.17 h (130 min)) lowered the estimate by about INR 2,900.15.',
      'Total stops (input: 0) lowered the estimate by about INR 1,301.18.',
      '13 further feature(s) are not shown individually; together they account for -INR 1,910.28.',
    ],
    interpretation:
      'The displayed features combine to a net -INR 17,656.92 against the baseline. Positive amounts add rupees to the baseline, negative amounts remove them. These are model attributions for this row, not causal airline pricing effects.',
    caveat: explanationResponse.caveat,
    generated_by: 'deterministic_template',
    language: 'en',
  },
  warnings: [],
  disclaimer: PHASE19_DISCLAIMER,
  created_at: '2026-11-27T16:00:00.000000Z',
}

export const explanationAnswerResponse: ExplanationAnswerResponse = {
  success: true,
  request_id: 'b2c3d4e5f60718293a4b5c6d7e8f9012',
  question: 'What increased my fare?',
  intent: 'increased',
  grounded: true,
  answer:
    'These model attributions raised the estimate: Days left (input: 15) raised the estimate by about INR 944.20.',
  facts_used: ['positive:days_left=944.20'],
  limitations: LIMITATIONS,
  method: 'SHAP TreeExplainer (tree_path_dependent)',
  assistant: 'deterministic_grounded_rules',
  disclaimer: PHASE19_DISCLAIMER,
  created_at: '2026-11-27T16:00:01.000000Z',
}

export const explanationAnswerUnsupportedResponse: ExplanationAnswerResponse = {
  ...explanationAnswerResponse,
  request_id: 'c3d4e5f60718293a4b5c6d7e8f901234',
  question: 'Will it rain tomorrow in Mumbai?',
  intent: 'unsupported',
  grounded: false,
  answer:
    'I can only answer from this prediction’s computed explanation. I do not have data to answer that question, so I will not guess. Try asking why the estimate differs from the baseline, which features raised or lowered it, which influence was strongest, what SHAP or the baseline means, or whether the fare is guaranteed.',
  facts_used: [],
}
