import asyncio
import json
import logging
import time
from functools import lru_cache
from typing import AsyncGenerator

from google import genai
from google.genai import types
from google.genai.errors import APIError
import openai
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from config.settings import get_settings
from utils.token_utils import count_tokens, select_papers_within_budget

logger = logging.getLogger(__name__)

# Providers
PROVIDER_OPENROUTER = "openrouter"
PROVIDER_GEMINI_FLASH = "gemini-flash"
PROVIDER_GEMINI_BACKUP = "gemini-backup"

@lru_cache(maxsize=4)
def _gemini_client(api_key: str) -> genai.Client:
    """Reuse one Gemini client per key (avoids reconnecting on every call)."""
    return genai.Client(api_key=api_key)


@lru_cache(maxsize=2)
def _openrouter_client(api_key: str) -> openai.AsyncOpenAI:
    return openai.AsyncOpenAI(base_url="https://openrouter.ai/api/v1", api_key=api_key)


# Circuit Breaker state
class CircuitBreaker:
    def __init__(self):
        self.failure_count: dict[str, int] = {
            PROVIDER_OPENROUTER: 0,
            PROVIDER_GEMINI_FLASH: 0,
            PROVIDER_GEMINI_BACKUP: 0,
        }
        self.cooldown_until: dict[str, float] = {
            PROVIDER_OPENROUTER: 0.0,
            PROVIDER_GEMINI_FLASH: 0.0,
            PROVIDER_GEMINI_BACKUP: 0.0,
        }
    
    def record_failure(self, provider: str):
        self.failure_count[provider] += 1
        if self.failure_count[provider] >= 3:
            logger.error(f"[CIRCUIT BREAKER] {provider} failed 3 times consecutively. Disabling for 60s.")
            self.cooldown_until[provider] = time.time() + 60.0
            
    def record_success(self, provider: str):
        self.failure_count[provider] = 0
        
    def is_available(self, provider: str) -> bool:
        if time.time() < self.cooldown_until[provider]:
            return False
        return True

_cb = CircuitBreaker()

def _extract_reason(e: Exception) -> str:
    if isinstance(e, APIError):
        return f"api_error_{getattr(e, 'code', 'unknown')}"
    return type(e).__name__

def _safe_fallback(stream: bool):
    msg = "I'm sorry, but the language models are currently overloaded. Please try again later."
    if stream:
        async def _generator():
            yield msg
        return _generator()
    return msg


async def _openrouter_call(prompt: str, system_prompt: str, stream: bool, max_tokens: int, temperature: float):
    settings = get_settings()
    if not settings.openrouter_api_key:
        raise ValueError("OpenRouter API key not configured")
        
    client = _openrouter_client(settings.openrouter_api_key)
    
    model = settings.openrouter_model
    
    response = await client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": str(prompt)}
        ],
        max_tokens=max_tokens,
        temperature=temperature,
        stream=stream,
    )
    
    if stream:
        async def _stream_generator():
            async for chunk in response:
                if chunk.choices and chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
        return _stream_generator()
    else:
        content = response.choices[0].message.content
        if not content:
            raise ValueError("Empty response from OpenRouter")
        return content


@retry(
    wait=wait_exponential(min=1, max=10),
    stop=stop_after_attempt(3),
    retry=retry_if_exception_type(APIError),
    reraise=True,
)
async def _gemini_call(prompt: str, system_prompt: str, stream: bool, max_tokens: int, temperature: float, backup: bool):
    settings = get_settings()
    api_key = settings.gemini_backup_api_key if backup else settings.gemini_api_key
    if not api_key:
        raise ValueError("Gemini API key not configured")
        
    client = _gemini_client(api_key)
    model = settings.gemini_model
    
    config = types.GenerateContentConfig(
        system_instruction=system_prompt,
        temperature=temperature,
        max_output_tokens=max_tokens,
    )
    
    if stream:
        response = await client.aio.models.generate_content_stream(
            model=model,
            contents=str(prompt),
            config=config
        )
        async def _stream_generator():
            async for chunk in response:
                if chunk.text:
                    yield chunk.text
        return _stream_generator()
    else:
        response = await client.aio.models.generate_content(
            model=model,
            contents=str(prompt),
            config=config
        )
        if not response.text:
            raise ValueError("Empty response from Gemini")
        return response.text


async def llm_complete(
    prompt: str,
    system_prompt: str = "You are a helpful research assistant.",
    node: str = "unknown",
    stream: bool = False,
    max_tokens: int = 4096,
    temperature: float = 0.3
):
    settings = get_settings()
    
    # Provider selection
    providers = []

    if settings.use_gemini:
        if _cb.is_available(PROVIDER_GEMINI_FLASH):
            providers.append(PROVIDER_GEMINI_FLASH)
        if _cb.is_available(PROVIDER_GEMINI_BACKUP) and settings.gemini_backup_api_key:
            providers.append(PROVIDER_GEMINI_BACKUP)

    if _cb.is_available(PROVIDER_OPENROUTER):
        providers.append(PROVIDER_OPENROUTER)
            
    if not providers:
        logger.error(f"[{node}] [all_providers] [] [no_providers_available]")
        return _safe_fallback(stream)
        
    attempts = 0
    fallback_path = []
    
    for provider in providers:
        if attempts >= 2: # Max 1 fallback jump (2 total attempts)
            break
            
        attempts += 1
        fallback_path_str = "->".join(fallback_path) if fallback_path else "none"
        
        try:
            if provider == PROVIDER_OPENROUTER:
                res = await _openrouter_call(prompt, system_prompt, stream, max_tokens, temperature)
            elif provider == PROVIDER_GEMINI_FLASH:
                res = await _gemini_call(prompt, system_prompt, stream, max_tokens, temperature, backup=False)
            elif provider == PROVIDER_GEMINI_BACKUP:
                res = await _gemini_call(prompt, system_prompt, stream, max_tokens, temperature, backup=True)
                
            _cb.record_success(provider)
            logger.info(f"[{node}] [{provider}] [{fallback_path_str}] [success]")
            return res
            
        except Exception as e:
            _cb.record_failure(provider)
            reason = _extract_reason(e)
            logger.warning(f"[{node}] [{provider}] [{fallback_path_str}] [{reason}]")
            fallback_path.append(provider)
            
    # If all allowed attempts exhausted
    fallback_path_str = "->".join(fallback_path) if fallback_path else "none"
    logger.error(f"[{node}] [all_failed] [{fallback_path_str}] [exhausted_retries]")
    return _safe_fallback(stream)


# Legacy builders retained for compatibility

class PromptString(str):
    def __new__(cls, value, builder=None, kwargs=None):
        obj = str.__new__(cls, value)
        obj.builder = builder
        obj.kwargs = kwargs or {}
        return obj

def build_claim_extraction_prompt(papers: list, template: str, model: str = "gemini-2.0-flash") -> str:
    fitted = select_papers_within_budget(
        [{"paper_id": p.paper_id, "title": p.title, "abstract": p.abstract} for p in papers],
        prompt_overhead_tokens=count_tokens(template),
        model=model,
    )
    result = template.replace("{papers_json}", json.dumps(fitted, ensure_ascii=False, indent=2))
    return PromptString(result, builder=build_claim_extraction_prompt, kwargs={"papers": papers, "template": template})

def build_synthesis_prompt(state: dict, template: str, model: str = "gemini-2.0-flash") -> str:
    clusters = state.get("clusters", {})
    conflicts = state.get("conflicts", [])
    query = state.get("query", "")
    evidence_records = state.get("evidence_records", {})
    theme_analytics = state.get("theme_analytics", {})
    gaps = state.get("gap_result", {}).get("gaps", [])

    conflicts_text = json.dumps([c.model_dump() for c in conflicts], ensure_ascii=False, indent=2)
    analytics_text = json.dumps(theme_analytics, ensure_ascii=False, indent=2)
    gaps_text = json.dumps(gaps, ensure_ascii=False, indent=2)

    # Convert clusters into evidence-rich JSON
    all_papers = []
    for cid, papers in clusters.items():
        for p in papers:
            if p.authors:
                first_author = p.authors[0]
                last_name = first_author.split(',')[0].strip().split(' ')[-1]
            else:
                last_name = "Unknown"
            year = str(p.published.year) if hasattr(p.published, 'year') else str(p.published)[:4]
            citation = f"[{last_name} et al., {year}]" if len(p.authors) > 1 else f"[{last_name}, {year}]"
            
            ev = evidence_records.get(p.paper_id)
            ev_dict = ev.model_dump() if ev else {"abstract": p.abstract}
            
            all_papers.append({
                "paper_id": p.paper_id,
                "citation": citation,
                "title": p.title,
                "cluster_id": str(cid),
                **ev_dict
            })
            
    # Simple budget fitting
    overhead_tokens = count_tokens(template + conflicts_text + analytics_text + gaps_text + query)
    fitted = select_papers_within_budget(all_papers, prompt_overhead_tokens=overhead_tokens, model=model)
    
    fitted_clusters: dict[str, list] = {}
    for p in fitted:
        fitted_clusters.setdefault(p["cluster_id"], []).append(p)
        
    clusters_text = json.dumps(fitted_clusters, ensure_ascii=False, indent=2)
    
    result = (
        template
        .replace("{query}", query)
        .replace("{clusters_json}", clusters_text)
        .replace("{theme_analytics_json}", analytics_text)
        .replace("{conflicts_json}", conflicts_text)
        .replace("{gaps_json}", gaps_text)
    )
    return PromptString(result, builder=build_synthesis_prompt, kwargs={"state": state, "template": template})

async def extract_claims_batch(prompt: str, node: str = "unknown") -> list[dict]:
    raw = await llm_complete(prompt, temperature=0.1, node=node)
    if isinstance(raw, AsyncGenerator):
        # Safety net (shouldn't happen since stream=False)
        return []
        
    raw = raw.strip()
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[-1]
    if raw.endswith("```"):
        raw = raw.rsplit("```", 1)[0]
    raw = raw.strip()
    # Handle 'json' marker at start
    if raw.startswith("json"):
        raw = raw[4:].strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        logger.error("Failed to parse claim extraction JSON: %s", raw[:500])
        raise ValueError(f"LLM returned unparseable JSON: {exc}") from exc
