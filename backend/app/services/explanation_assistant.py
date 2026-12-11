"""Deterministic, grounded explanation assistant.

There is no external model call and no network access here. Each answer is composed from the SHAP
explanation that the server has just recomputed for the same inputs, so the assistant cannot invent a
feature, amount or cause. Recognised questions map to a small set of intents; everything else is
answered with an explicit "not answerable from this explanation" response.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from backend.app.schemas.explanation import PredictionExplanationResponse

LIMITATIONS = [
    "Answers use only this request's model explanation; the assistant has no external data source.",
    "Feature contributions are model attributions, not causal airline pricing decisions.",
    "The estimate is not a live fare, availability check or booking quotation.",
    "The training corpus has no departure date or booking timestamp, so calendar and seasonal "
    "effects are not modelled.",
]


def _money(value: float) -> str:
    return f"INR {value:,.2f}"


def _signed(value: float) -> str:
    return f"+INR {value:,.2f}" if value >= 0 else f"-INR {abs(value):,.2f}"


def _with_value(item: dict[str, Any]) -> str:
    value = item.get("input_value")
    return f"{item['label']} (input: {value})" if value else item["label"]


@dataclass(frozen=True)
class AssistantAnswer:
    intent: str
    grounded: bool
    answer: str
    facts_used: list[str]


class ExplanationAssistant:
    """Rule-based question answering over an already-computed explanation."""

    def answer(self, question: str, explanation: PredictionExplanationResponse) -> AssistantAnswer:
        text = " ".join(question.lower().split())
        contributions = [item.model_dump() for item in explanation.contributions]
        positives = [item for item in contributions if item["contribution_inr"] > 0.005]
        negatives = [item for item in contributions if item["contribution_inr"] < -0.005]
        strongest = contributions[0] if contributions else None
        final = explanation.prediction.estimated_fare
        baseline = explanation.baseline_fare
        net = explanation.net_feature_effect_inr

        if any(word in text for word in ("live", "current price", "today's fare", "availability")):
            facts = [f"final_estimate={final:.2f}"]
            return AssistantAnswer(
                intent="live_fare",
                grounded=True,
                answer=(
                    f"No. {_money(final)} is a model estimate, not a live fare or an availability "
                    "check. The system has no live airline feed and cannot confirm a bookable price."
                ),
                facts_used=facts,
            )

        if any(
            word in text
            for word in ("guarantee", "guaranteed", "trust", "reliable", "accurate", "sure")
        ):
            interval = (
                f"The empirical interval is {_money(explanation.prediction.lower_bound or 0)} to "
                f"{_money(explanation.prediction.upper_bound or 0)}."
                if explanation.prediction.lower_bound is not None
                and explanation.prediction.upper_bound is not None
                else "No empirical interval is attached to this response."
            )
            facts = [f"final_estimate={final:.2f}", "interval_is_empirical=true"]
            return AssistantAnswer(
                intent="guarantee",
                grounded=True,
                answer=(
                    "No, it is not a guaranteed fare. It is the trained model's estimate for these "
                    f"inputs. {interval} That interval describes model error measured on the training "
                    "corpus, not a promised price range, and no live inventory is consulted."
                ),
                facts_used=facts,
            )

        if "baseline" in text:
            facts = [f"baseline={baseline:.2f}", f"net_feature_effect={net:.2f}"]
            return AssistantAnswer(
                intent="baseline",
                grounded=True,
                answer=(
                    f"The baseline is {_money(baseline)}: the model output before this row's feature "
                    "attributions are applied. This itinerary's features then move the value by a net "
                    f"{_signed(net)}, producing the final estimate of {_money(final)}. The baseline is "
                    "not a typical market fare and not a minimum price."
                ),
                facts_used=facts,
            )

        if any(word in text for word in ("shap", "method", "calculated", "computed")):
            facts = [
                f"baseline={baseline:.2f}",
                f"final_estimate={final:.2f}",
                f"reconciliation_difference={explanation.reconciliation.difference_inr:.2f}",
            ]
            return AssistantAnswer(
                intent="method",
                grounded=True,
                answer=(
                    f"{explanation.method} was run on this exact encoded row. It starts from the "
                    f"baseline of {_money(baseline)} and assigns each source feature a signed rupee "
                    f"effect; together with the omitted-feature remainder they reconstruct "
                    f"{_money(explanation.reconciliation.reconstructed_fare)}, within "
                    f"{_money(explanation.reconciliation.tolerance_inr)} of the model's "
                    f"{_money(final)}. SHAP describes this model's output, not real-world causation."
                ),
                facts_used=facts,
            )

        if any(word in text for word in ("lower", "decrease", "reduced", "cheaper", "negative")):
            if not negatives:
                qualified = (
                    "None of the displayed features lowered the estimate"
                    if explanation.other_contributions_inr >= 0
                    else "No displayed feature lowered the estimate, but the omitted features have a "
                    "negative net effect"
                )
                return AssistantAnswer(
                    intent="decreased",
                    grounded=True,
                    answer=(
                        f"{qualified}. Features outside the displayed top list are summarised in "
                        f"the omitted remainder of {_signed(explanation.other_contributions_inr)}, "
                        "so an individual decrease may exist there without being shown."
                    ),
                    facts_used=[
                        "displayed_negative_contributions=0",
                        f"omitted_remainder={explanation.other_contributions_inr:.2f}",
                    ],
                )
            lines = [
                f"{_with_value(item)} lowered the estimate by about {_money(abs(item['contribution_inr']))}."
                for item in negatives[:4]
            ]
            facts = [
                f"negative:{item['feature']}={item['contribution_inr']:.2f}" for item in negatives[:4]
            ]
            return AssistantAnswer(
                intent="decreased",
                grounded=True,
                answer="These model attributions lowered the estimate: " + " ".join(lines),
                facts_used=facts,
            )

        if any(
            word in text
            for word in ("increase", "higher", "raised", "raise", "expensive", "positive")
        ):
            if not positives:
                qualified = (
                    "None of the displayed features raised the estimate"
                    if explanation.other_contributions_inr <= 0
                    else "No displayed feature raised the estimate, but the omitted features have a "
                    "positive net effect"
                )
                return AssistantAnswer(
                    intent="increased",
                    grounded=True,
                    answer=(
                        f"{qualified}. Features outside the displayed top list are summarised in "
                        f"the omitted remainder of {_signed(explanation.other_contributions_inr)}, "
                        "so an individual increase may exist there without being shown."
                    ),
                    facts_used=[
                        "displayed_positive_contributions=0",
                        f"omitted_remainder={explanation.other_contributions_inr:.2f}",
                    ],
                )
            lines = [
                f"{_with_value(item)} raised the estimate by about {_money(item['contribution_inr'])}."
                for item in positives[:4]
            ]
            facts = [
                f"positive:{item['feature']}={item['contribution_inr']:.2f}" for item in positives[:4]
            ]
            return AssistantAnswer(
                intent="increased",
                grounded=True,
                answer="These model attributions raised the estimate: " + " ".join(lines),
                facts_used=facts,
            )

        if any(
            word in text
            for word in ("most", "strongest", "influence", "important", "biggest", "main", "top")
        ):
            if strongest is None:
                return AssistantAnswer(
                    intent="strongest",
                    grounded=False,
                    answer="This explanation contains no ranked feature contributions.",
                    facts_used=[],
                )
            facts = [f"top_feature={strongest['feature']}", f"top_value={strongest['contribution_inr']:.2f}"]
            return AssistantAnswer(
                intent="strongest",
                grounded=True,
                answer=(
                    f"The strongest shown influence was {_with_value(strongest)}, with a signed "
                    f"contribution of {_signed(strongest['contribution_inr'])}. This is the largest "
                    f"absolute effect among the {len(contributions)} displayed features; its direction "
                    "only says whether it moved this model output up or down."
                ),
                facts_used=facts,
            )

        if "why" in text or "price" in text or "fare" in text or "high" in text:
            top_lines: list[str] = []
            if positives:
                item = positives[0]
                top_lines.append(
                    f"the largest increase shown was {_with_value(item)} at "
                    f"{_signed(item['contribution_inr'])}"
                )
            if negatives:
                item = negatives[0]
                top_lines.append(
                    f"the largest decrease shown was {_with_value(item)} at "
                    f"{_signed(item['contribution_inr'])}"
                )
            driver_text = "; ".join(top_lines) if top_lines else "no single shown feature dominated"
            facts = [
                f"final_estimate={final:.2f}",
                f"baseline={baseline:.2f}",
                f"net_feature_effect={net:.2f}",
            ]
            return AssistantAnswer(
                intent="why",
                grounded=True,
                answer=(
                    f"The model began at {_money(baseline)} and applied this itinerary's features for "
                    f"a net effect of {_signed(net)}, reaching {_money(final)}. Among the displayed "
                    f"contributions, {driver_text}. These are model attributions, not proof of an "
                    "airline's pricing reason."
                ),
                facts_used=facts,
            )

        return AssistantAnswer(
            intent="unsupported",
            grounded=False,
            answer=(
                "I can only answer from this prediction's computed explanation. I do not have data "
                "to answer that question, so I will not guess. Try asking why the estimate differs "
                "from the baseline, which features raised or lowered it, which influence was "
                "strongest, what SHAP or the baseline means, or whether the fare is guaranteed."
            ),
            facts_used=[],
        )
