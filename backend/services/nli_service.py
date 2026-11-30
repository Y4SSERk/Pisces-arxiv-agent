import json
import logging
from services.llm_service import llm_complete

logger = logging.getLogger(__name__)

async def get_nli_scores(premise: str, hypothesis: str) -> dict[str, float]:
    """Returns probabilities for entailment, neutral, and contradiction using Gemini."""
    prompt = f"""
    Analyze the relationship between the Premise and the Hypothesis.
    Classify the relationship as exactly one of: "entailment", "contradiction", or "neutral".
    Return ONLY a JSON object with confidence scores (0.0 to 1.0) for each category.
    Example output: {{"entailment": 0.8, "contradiction": 0.1, "neutral": 0.1}}
    
    Premise: {premise}
    Hypothesis: {hypothesis}
    """
    try:
        response = await llm_complete(
            prompt,
            system_prompt="You are a strict Natural Language Inference engine. Output ONLY valid JSON.",
            node="nli_service",
            temperature=0.0
        )
        response = response.strip()
        if response.startswith("```"):
            response = response.split("\n", 1)[-1]
        if response.endswith("```"):
            response = response.rsplit("```", 1)[0]
        if response.startswith("json"):
            response = response[4:].strip()
            
        scores = json.loads(response)
        return {
            "entailment": float(scores.get("entailment", 0.0)),
            "contradiction": float(scores.get("contradiction", 0.0)),
            "neutral": float(scores.get("neutral", 0.0)),
        }
    except Exception as e:
        logger.error(f"Gemini NLI Error: {e}")
        return {"contradiction": 0.0, "entailment": 0.0, "neutral": 0.0, "unknown": 1.0}

async def is_contradiction(premise: str, hypothesis: str, threshold: float = 0.75) -> bool:
    scores = await get_nli_scores(premise, hypothesis)
    return scores.get("contradiction", 0.0) >= threshold

async def is_entailment(premise: str, hypothesis: str, threshold: float = 0.5) -> bool:
    scores = await get_nli_scores(premise, hypothesis)
    return scores.get("entailment", 0.0) >= threshold
