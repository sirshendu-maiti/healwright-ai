from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional


class HealingDecisionType:
    AUTO_HEALED = "auto_healed"
    ESCALATED_AMBIGUOUS = "escalated_ambiguous"
    REJECTED_LOW_CONFIDENCE = "rejected_low_confidence"
    UNHEALED_NO_CANDIDATES = "unhealed_no_candidates"
    NOT_ELIGIBLE = "not_eligible"


@dataclass
class HealingDecision:
    decision: str
    should_retry: bool
    replacement_locator: Optional[str]
    confidence_score: float
    reason: str
    top_candidate: Optional[Dict[str, Any]]
    similarity_breakdown: Dict[str, Any]


class HealingDecisionEngine:
    """Evaluates ranked candidates against confidence threshold and ambiguity margin."""

    @staticmethod
    def evaluate(
        ranked_candidates: List[Dict[str, Any]],
        confidence_threshold: float = 0.75,
        ambiguity_margin: float = 0.05,
    ) -> HealingDecision:
        if not ranked_candidates:
            return HealingDecision(
                decision=HealingDecisionType.UNHEALED_NO_CANDIDATES,
                should_retry=False,
                replacement_locator=None,
                confidence_score=0.0,
                reason="No compatible interactive candidates were found in the current DOM.",
                top_candidate=None,
                similarity_breakdown={},
            )

        top = ranked_candidates[0]
        top_score = float(top["confidence_score"])

        if top_score < confidence_threshold:
            return HealingDecision(
                decision=HealingDecisionType.REJECTED_LOW_CONFIDENCE,
                should_retry=False,
                replacement_locator=top.get("locator"),
                confidence_score=top_score,
                reason=(
                    f"Best candidate '{top.get('locator')}' scored {top_score:.3f}, "
                    f"which is below the configured confidence threshold ({confidence_threshold:.2f})."
                ),
                top_candidate=top,
                similarity_breakdown=top.get("similarity_breakdown", {}),
            )

        if len(ranked_candidates) >= 2:
            second = ranked_candidates[1]
            second_score = float(second["confidence_score"])
            gap = top_score - second_score
            if second_score >= confidence_threshold and gap < ambiguity_margin:
                return HealingDecision(
                    decision=HealingDecisionType.ESCALATED_AMBIGUOUS,
                    should_retry=False,
                    replacement_locator=top.get("locator"),
                    confidence_score=top_score,
                    reason=(
                        f"Ambiguous candidates detected: '{top.get('locator')}' ({top_score:.3f}) and "
                        f"'{second.get('locator')}' ({second_score:.3f}) are within margin {ambiguity_margin:.2f}. "
                        f"Escalated for manual review."
                    ),
                    top_candidate=top,
                    similarity_breakdown=top.get("similarity_breakdown", {}),
                )

        return HealingDecision(
            decision=HealingDecisionType.AUTO_HEALED,
            should_retry=True,
            replacement_locator=top.get("locator"),
            confidence_score=top_score,
            reason=(
                f"Candidate '{top.get('locator')}' scored {top_score:.3f} "
                f"(>= threshold {confidence_threshold:.2f}) and was selected for automatic healing."
            ),
            top_candidate=top,
            similarity_breakdown=top.get("similarity_breakdown", {}),
        )
