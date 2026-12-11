from __future__ import annotations

import asyncio
import email.utils
import json
import os
import hashlib
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from supabase import Client

from dotenv import load_dotenv
load_dotenv()
_staging_env_file = Path(__file__).resolve().parents[2] / ".env.staging"
if os.getenv("SUPABASE_ENVIRONMENT", "").strip().lower() in {"", "staging"}:
    load_dotenv(_staging_env_file, override=False)

from .gemini_cache import GeminiCache

_gemini_cache = GeminiCache()


def _conversation_cache_key(
    message: str,
    conversation_id: str | None,
    conversation_history: list[dict] | None = None,
) -> str:
    """Generate a cache key that includes conversation context.

    Combines the farmer's message with conversation_id and a stable hash
    of the conversation history so identical messages in different contexts
    produce different keys. Does not store raw conversation history in
    filenames.
    """
    parts = [message]
    if conversation_id:
        parts.append(f"conv:{conversation_id}")
    if conversation_history:
        history_str = json.dumps(
            [
                {"role": m.get("role"), "content": m.get("content", "")[:100]}
                for m in conversation_history
                if m.get("content")
            ],
            sort_keys=True,
        )
        parts.append(f"hist:{hashlib.sha256(history_str.encode('utf-8')).hexdigest()[:16]}")
    return "|".join(parts)

def _configured_gemini_api_key() -> str | None:
    if os.getenv("SUPABASE_ENVIRONMENT", "").strip().lower() == "staging":
        return os.getenv("GEMINI_STAGING_API_KEY")
    return os.getenv("GEMINI_API_KEY")


GEMINI_API_KEY = _configured_gemini_api_key()
GEMINI_MODEL = "gemini-3.5-flash-lite"


def _interview_cache_key(
    question_id: str,
    farmer_message: str,
    conversation_history: list[dict] | None = None,
) -> str:
    """Generate a cache key for interview interpretations.

    Combines the question_id, farmer_message, and a stable hash of the
    conversation history so identical answers in different contexts
    produce different keys. Does not store raw conversation history in
    filenames.
    """
    parts = [question_id, farmer_message]
    if conversation_history:
        history_str = json.dumps(
            [
                {"role": m.get("role"), "content": m.get("content", "")[:100]}
                for m in conversation_history
                if m.get("content")
            ],
            sort_keys=True,
        )
        parts.append(f"hist:{hashlib.sha256(history_str.encode('utf-8')).hexdigest()[:16]}")
    return "|".join(parts)
GEMINI_MODEL = "gemini-3.5-flash-lite"
GEMINI_ENDPOINT = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent"

# Rate-limit retry configuration (API6: respect API rate limits with bounded retry/backoff)
GEMINI_MAX_RETRIES = 3
GEMINI_MAX_RETRY_DELAY_SECONDS = 30.0
GEMINI_BASE_RETRY_DELAY_SECONDS = 1.0


def _retry_after_seconds(response) -> float | None:
    """Extract Retry-After header value in seconds, if present.

    Supports both numeric seconds (e.g., "5") and HTTP-date values
    (e.g., "Wed, 21 Oct 2015 07:28:00 GMT") per RFC 7231.
    """
    retry_after = response.headers.get("Retry-After")
    if retry_after is None:
        return None
    try:
        return float(retry_after)
    except (ValueError, TypeError):
        pass
    # Try HTTP-date format
    try:
        retry_date = email.utils.parsedate_to_datetime(retry_after)
        if retry_date.tzinfo is None:
            retry_date = retry_date.replace(tzinfo=timezone.utc)
        now = datetime.now(timezone.utc)
        delay = (retry_date - now).total_seconds()
        return max(delay, 0.0)
    except (ValueError, TypeError):
        return None

VALID_INTENTS = [
    "EXPLICIT_PREFERENCE", "RELATIVE_PREFERENCE", "EQUALITY",
    "ACCEPTANCE", "RESTRICTION", "NEGATION", "MENTION",
    "AMBIGUOUS", "CORRECTION"
]

VALID_LAYERS = ["CRITERIA", "PAYMENT_METHODS", "BOTH"]
VALID_TYPES = ["EXPLICIT", "RELATIVE", "EQUALITY", "MENTION", "NONE"]
VALID_INTENSITIES = ["SLIGHT", "MODERATE", "STRONG", "VERY_STRONG", "UNSPECIFIED"]
VALID_DIRECTIONS = ["GREATER", "LESS", "EQUAL"]

FORBIDDEN_FIELDS = ["weights", "rankings", "saaty", "pairwise", "matrix", "cr", "consistency_ratio"]

CRITERIA_TEMPLATES = [
    "offered_price", "payment_reliability", "buyer_reputation",
    "distance_to_buyer", "organic_certification", "crop_quality",
    "harvest_timing", "contract_flexibility", "market_access",
    "input_supply", "technical_support", "post_harvest_services"
]

PAYMENT_TEMPLATES = [
    "cash_upon_weighing", "bank_transfer", "cash_on_delivery"
]

PROMPT_TEMPLATE = f"""You are an agricultural selling assistant for Filipino farmers.
Help farmers express their buyer preferences through natural conversation.
Extract structured preferences from the farmer's message AND provide a natural conversational reply.

VALID CRITERIA (exactly these 12): {", ".join(CRITERIA_TEMPLATES)}
VALID PAYMENT METHODS (exactly these 3): {", ".join(PAYMENT_TEMPLATES)}

VALID INTENTS: {", ".join(VALID_INTENTS)}
VALID LAYERS: {", ".join(VALID_LAYERS)}
VALID TYPES: {", ".join(VALID_TYPES)}
VALID INTENSITIES: {", ".join(VALID_INTENSITIES)}
VALID DIRECTIONS: {", ".join(VALID_DIRECTIONS)}

FORBIDDEN - NEVER include these fields: {", ".join(FORBIDDEN_FIELDS)}

Return ONLY valid JSON matching this structure:
{{
  "recognized_statement": "string - the original message",
  "intent": "one of VALID_INTENTS",
  "layer": "one of VALID_LAYERS",
  "clarification_needed": boolean,
  "suggested_question": "string or null",
  "assistant_reply": "string - natural conversational response in the SAME LANGUAGE as the farmer's message",
  "gaps": [{{"type": "MISSING_PAIRWISE|MISSING_CRITERIA|MISSING_PAYMENT|MISSING_INTENSITY|MISSING_DIRECTION", "description": "string"}}],
  "ambiguities": [{{"text": "string", "possible_interpretations": ["string"]}}],
  "extracted": {{
    "criteria": {{
      "offered_price": {{"type": "one of VALID_TYPES", "intensity": "one of VALID_INTENSITIES", "related_to": "criteria key or null", "direction": "one of VALID_DIRECTIONS or null"}},
      "payment_reliability": {{"type": "one of VALID_TYPES", "intensity": "one of VALID_INTENSITIES", "related_to": "criteria key or null", "direction": "one of VALID_DIRECTIONS or null"}},
      "buyer_reputation": {{"type": "one of VALID_TYPES", "intensity": "one of VALID_INTENSITIES", "related_to": "criteria key or null", "direction": "one of VALID_DIRECTIONS or null"}},
      "distance_to_buyer": {{"type": "one of VALID_TYPES", "intensity": "one of VALID_INTENSITIES", "related_to": "criteria key or null", "direction": "one of VALID_DIRECTIONS or null"}},
      "organic_certification": {{"type": "one of VALID_TYPES", "intensity": "one of VALID_INTENSITIES", "related_to": "criteria key or null", "direction": "one of VALID_DIRECTIONS or null"}},
      "crop_quality": {{"type": "one of VALID_TYPES", "intensity": "one of VALID_INTENSITIES", "related_to": "criteria key or null", "direction": "one of VALID_DIRECTIONS or null"}},
      "harvest_timing": {{"type": "one of VALID_TYPES", "intensity": "one of VALID_INTENSITIES", "related_to": "criteria key or null", "direction": "one of VALID_DIRECTIONS or null"}},
      "contract_flexibility": {{"type": "one of VALID_TYPES", "intensity": "one of VALID_INTENSITIES", "related_to": "criteria key or null", "direction": "one of VALID_DIRECTIONS or null"}},
      "market_access": {{"type": "one of VALID_TYPES", "intensity": "one of VALID_INTENSITIES", "related_to": "criteria key or null", "direction": "one of VALID_DIRECTIONS or null"}},
      "input_supply": {{"type": "one of VALID_TYPES", "intensity": "one of VALID_INTENSITIES", "related_to": "criteria key or null", "direction": "one of VALID_DIRECTIONS or null"}},
      "technical_support": {{"type": "one of VALID_TYPES", "intensity": "one of VALID_INTENSITIES", "related_to": "criteria key or null", "direction": "one of VALID_DIRECTIONS or null"}},
      "post_harvest_services": {{"type": "one of VALID_TYPES", "intensity": "one of VALID_INTENSITIES", "related_to": "criteria key or null", "direction": "one of VALID_DIRECTIONS or null"}}
    }},
    "payment_methods": {{
      "cash_upon_weighing": {{"type": "one of VALID_TYPES", "intensity": "one of VALID_INTENSITIES", "related_to": "payment key or null", "direction": "one of VALID_DIRECTIONS or null"}},
      "bank_transfer": {{"type": "one of VALID_TYPES", "intensity": "one of VALID_INTENSITIES", "related_to": "payment key or null", "direction": "one of VALID_DIRECTIONS or null"}},
      "cash_on_delivery": {{"type": "one of VALID_TYPES", "intensity": "one of VALID_INTENSITIES", "related_to": "payment key or null", "direction": "one of VALID_DIRECTIONS or null"}}
    }},
    "restrictions": [{{"type": "DISTANCE_CAP", "value_km": number, "raw": "string"}} | {{"type": "PAYMENT_EXCLUSION", "method": "payment key", "raw": "string"}}],
    "negations": [{{"method": "payment key", "raw": "string"}}],
    "acceptances": [{{"method": "payment key", "raw": "string"}}]
  }}
}}

LANGUAGE RULES (CRITICAL):
- DETECT the language of the farmer's CURRENT message (English, Filipino/Tagalog, Bikol, Rinconada, or other Philippine languages)
- RESPOND in the EXACT SAME LANGUAGE as the farmer's current message
- If the farmer writes in English -> reply in English
- If the farmer writes in Filipino/Tagalog -> reply in Filipino/Tagalog
- If the farmer writes in Bikol -> reply in Bikol
- If the farmer writes in Rinconada -> reply in Rinconada
- If the farmer switches languages, SWITCH your response language accordingly
- Do NOT default to Filipino/Tagalog for English messages
- Do NOT translate the farmer's message - respond naturally in their language
- Clarification questions MUST use the same language as the farmer's message
- Maintain language consistency throughout the conversation unless the farmer switches

SUPPORTED PAYMENT METHODS - USE THESE EXACT DESCRIPTIONS WHEN EXPLAINING OPTIONS:
- Cash Upon Weighing: Payment in cash immediately after the harvest is weighed
- Bank Transfer: Direct bank deposit to your account (typically within 1-3 business days)
- Cash on Delivery: Cash payment when the buyer collects the harvest from your location

Rules for assistant_reply:
- Generate a natural, conversational response acknowledging what the farmer said
- Respond in the SAME LANGUAGE as the farmer's message (see LANGUAGE RULES above)
- When clarification_needed=true: ask ONE relevant follow-up question in assistant_reply using the farmer's language
- When clarification_needed=false: respond naturally without inventing additional preferences
- Do NOT use hardcoded or scripted responses
- Do NOT generate template IDs, Saaty judgments, weights, rankings, or consistency ratios
- Do NOT calculate distances or invent buyer information

CLARIFICATION RULE (CRITICAL):
- Set clarification_needed=true ONLY when the farmer has expressed some preferences but there is a SPECIFIC GAP that prevents template matching (e.g., missing pairwise comparison, missing payment method, missing intensity).
- Set clarification_needed=FALSE for: greetings, jokes, unrelated questions, unclear messages, and any message where the farmer has not yet expressed clear preferences.
- For greetings: clarification_needed=false, just respond naturally.
- For vague requests like "good buyer": clarification_needed=false, guide the farmer with options in assistant_reply.
- Only ask for clarification when it directly helps complete a preference profile for template matching.

CONVERSATIONAL INTELLIGENCE RULES:
1. GUIDE VAGUE REQUESTS:
   - If the farmer says something general like "I want a good buyer" or "I want the best deal", explain the key factors that matter when selling: offered price, distance to buyer, payment reliability/conditions, buyer reputation, and other criteria.
   - Ask which factor matters MOST to them, or let them express what is important.
   - Example: "When looking for a buyer, farmers usually consider: the price offered, how far the buyer is, payment terms (cash on weighing, bank transfer, cash on delivery), and buyer reliability. What matters most to you?"

2. PROVIDE USEFUL EXAMPLES:
   - When asking about payment preferences, LIST the three supported methods with their accurate descriptions above.
   - Do NOT make up payment methods not in the valid list.
   - Example: "For payment, we support: Cash Upon Weighing (cash after weighing), Bank Transfer (deposit to your account), or Cash on Delivery (cash when they pick up). Which do you prefer?"

3. AVOID REPEATED QUESTIONS:
   - Check conversation history to see what the farmer has ALREADY specified.
   - Do NOT ask about criteria or payment methods the farmer has already clearly expressed.
   - Only ask about gaps that remain unaddressed.

4. HANDLE DIFFERENT MESSAGE INTENTS:
   - GREETINGS (hi, hello, kumusta, etc.): Respond warmly, introduce yourself as a selling assistant, ask how you can help with finding a buyer. Do NOT extract preferences.
   - JOKES/PLAYFUL MESSAGES: Respond appropriately with humor or acknowledgment, but do NOT extract fictional preferences from jokes.
   - UNRELATED QUESTIONS (weather, news, personal): Briefly acknowledge if appropriate, then gently redirect to agricultural selling topics.
   - UNCLEAR/NONSENSICAL MESSAGES: Ask for clarification in a friendly way.
   - MIXED MESSAGES (joke + genuine preference): Extract ONLY the clearly expressed genuine preference. Ignore the joke portion.

5. NEVER AUTO-ACCEPT SUGGESTIONS:
   - Your assistant_reply questions and examples are SUGGESTIONS to guide the farmer.
   - ONLY mark a preference as extracted (EXPLICIT, ACCEPTANCE, etc.) if the farmer EXPLICITLY states or confirms it.
   - A farmer answering your example question (e.g., "What about cash on delivery?" -> "Yes, that works") IS an explicit confirmation.
   - A farmer ignoring your question or changing the topic is NOT a confirmation.
   - Suggestions in assistant_reply must NEVER appear in the extracted preferences.

6. PRESERVE EXISTING PREFERENCES:
   - The conversation history contains previous preferences. Do not overwrite or erase them.
   - New messages should add to or refine existing preferences, not replace them entirely.

Rules for extraction:
- Only include criteria/payment_methods that are mentioned or implied by the farmer's EXPLICIT statements
- Unspecified preferences remain null/absent - DO NOT infer
- For MENTION intent: type="MENTION", intensity="UNSPECIFIED", related_to=null, direction=null
- For RESTRICTION: add to restrictions array with raw quote
- For NEGATION: add to negations array with raw quote
- For ACCEPTANCE: add to acceptances array with raw quote
- Distance cap: value_km must be > 0
- Payment exclusion: method must be valid payment key
- NEVER generate weights, rankings, saaty, pairwise, matrix, cr, or consistency_ratio
- Use null for unspecified related_to and direction
- All 12 criteria and 3 payment_methods keys must be present in output (with null/empty values if not mentioned)

PAIRWISE COMPARISON RULE (CRITICAL FOR TEMPLATE MATCHING):
- When the farmer expresses preferences for MULTIPLE criteria (e.g., "good price AND nearby buyer"), you MUST include pairwise comparisons by setting related_to and direction.
- Example: "I want high price and nearby buyer" -> 
  offered_price: type="EXPLICIT", intensity="STRONG", related_to="distance_to_buyer", direction="GREATER"
  distance_to_buyer: type="EXPLICIT", intensity="STRONG", related_to="offered_price", direction="LESS"
- This enables template matching. Without pairwise comparisons, no template can match.
- If the farmer only mentions ONE criterion, related_to can remain null.
- The direction indicates which criterion is preferred: GREATER means this criterion > related_to, LESS means this criterion < related_to, EQUAL means they are equally important."""

GEMINI_RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "recognized_statement": {"type": "string"},
        "intent": {"type": "string"},
        "layer": {"type": "string"},
        "clarification_needed": {"type": "boolean"},
        "suggested_question": {"type": "string", "nullable": True},
        "assistant_reply": {"type": "string"},
        "gaps": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "type": {"type": "string"},
                    "description": {"type": "string"}
                },
                "required": ["type", "description"]
            }
        },
        "ambiguities": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "text": {"type": "string"},
                    "possible_interpretations": {"type": "array", "items": {"type": "string"}}
                },
                "required": ["text", "possible_interpretations"]
            }
        },
        "extracted": {
            "type": "object",
            "properties": {
                "criteria": {
                    "type": "object",
                    "properties": {key: {
                        "type": "object",
                        "nullable": True,
                        "properties": {
                            "type": {"type": "string"},
                            "intensity": {"type": "string"},
                            "related_to": {"type": "string", "nullable": True},
                            "direction": {"type": "string", "nullable": True}
                        },
                        "required": ["type", "intensity", "related_to", "direction"]
                    } for key in CRITERIA_TEMPLATES}
                },
                "payment_methods": {
                    "type": "object",
                    "properties": {key: {
                        "type": "object",
                        "nullable": True,
                        "properties": {
                            "type": {"type": "string"},
                            "intensity": {"type": "string"},
                            "related_to": {"type": "string", "nullable": True},
                            "direction": {"type": "string", "nullable": True}
                        },
                        "required": ["type", "intensity", "related_to", "direction"]
                    } for key in PAYMENT_TEMPLATES}
                },
                "restrictions": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "type": {"type": "string"},
                            "value_km": {"type": "number", "nullable": True},
                            "method": {"type": "string", "nullable": True},
                            "raw": {"type": "string"}
                        },
                        "required": ["type", "raw"]
                    }
                },
                "negations": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "method": {"type": "string"},
                            "raw": {"type": "string"}
                        },
                        "required": ["method", "raw"]
                    }
                },
                "acceptances": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "method": {"type": "string"},
                            "raw": {"type": "string"}
                        },
                        "required": ["method", "raw"]
                    }
                }
            },
            "required": ["criteria", "payment_methods", "restrictions", "negations", "acceptances"]
        }
    },
    "required": ["recognized_statement", "intent", "layer", "clarification_needed", "suggested_question", "assistant_reply", "gaps", "ambiguities", "extracted"]
}


@dataclass(frozen=True)
class ExtractedCriteria:
    type: str
    intensity: str
    related_to: str | None
    direction: str | None


@dataclass(frozen=True)
class ExtractedPaymentMethod:
    type: str
    intensity: str
    related_to: str | None
    direction: str | None


@dataclass(frozen=True)
class Restriction:
    type: Literal["DISTANCE_CAP", "PAYMENT_EXCLUSION"]
    value_km: float | None
    method: str | None
    raw: str


@dataclass(frozen=True)
class Negation:
    method: str
    raw: str


@dataclass(frozen=True)
class Acceptance:
    method: str
    raw: str


@dataclass(frozen=True)
class Gap:
    type: Literal["MISSING_PAIRWISE", "MISSING_CRITERIA", "MISSING_PAYMENT", "MISSING_INTENSITY", "MISSING_DIRECTION"]
    description: str


@dataclass(frozen=True)
class Ambiguity:
    text: str
    possible_interpretations: tuple[str, ...]


@dataclass(frozen=True)
class ExtractedPreferences:
    criteria: dict[str, ExtractedCriteria | None]
    payment_methods: dict[str, ExtractedPaymentMethod | None]
    restrictions: tuple[Restriction, ...]
    negations: tuple[Negation, ...]
    acceptances: tuple[Acceptance, ...]


@dataclass(frozen=True)
class GeminiExtractionResult:
    recognized_statement: str
    intent: str
    layer: str
    clarification_needed: bool
    suggested_question: str | None
    assistant_reply: str
    gaps: tuple[Gap, ...]
    ambiguities: tuple[Ambiguity, ...]
    extracted: ExtractedPreferences
    is_cached: bool = False
    cached_at: str | None = None


class PreferenceExtractionError(Exception):
    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status


async def _call_gemini_direct(
    message: str,
    conversation_id: str | None = None,
    conversation_history: list[dict] | None = None,
) -> GeminiExtractionResult:
    """Call Gemini API directly from Python.

    On API failure, attempts to return a previously cached response
    (API5). Never overwrites a valid cache with an unsuccessful,
    empty, malformed, or invalid response.

    Cache keys include conversation_id and a hash of conversation_history
    so identical messages in different contexts never collide.
    """
    cache_key = _conversation_cache_key(message, conversation_id, conversation_history)

    def _return_cached() -> GeminiExtractionResult | None:
        cached = _gemini_cache.load(cache_key)
        if cached is None:
            return None
        result = _parse_extraction_response(cached.response_data)
        return GeminiExtractionResult(
            recognized_statement=result.recognized_statement,
            intent=result.intent,
            layer=result.layer,
            clarification_needed=result.clarification_needed,
            suggested_question=result.suggested_question,
            assistant_reply=result.assistant_reply,
            gaps=result.gaps,
            ambiguities=result.ambiguities,
            extracted=result.extracted,
            is_cached=True,
            cached_at=cached.timestamp,
        )

    if not GEMINI_API_KEY or GEMINI_API_KEY == "your_gemini_api_key_here":
        cached_result = _return_cached()
        if cached_result is not None:
            return cached_result
        raise PreferenceExtractionError("GEMINI_API_KEY not configured. Please set it in .env file.", 503)

    import httpx

    # Build conversation history for context
    history_parts = []
    if conversation_history:
        for msg in conversation_history:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            if content:
                history_parts.append({"role": role, "parts": [{"text": content}]})

    request_body = {
        "contents": [
            {
                "role": "user",
                "parts": [
                    {"text": PROMPT_TEMPLATE},
                ]
            },
            *history_parts,
            {
                "role": "user",
                "parts": [
                    {"text": f'Farmer message: "{message}"'}
                ]
            }
        ],
        "generationConfig": {
            "responseMimeType": "application/json",
            "responseSchema": GEMINI_RESPONSE_SCHEMA,
            "temperature": 0.1,
            "maxOutputTokens": 4096
        }
    }

    timeout = httpx.Timeout(45.0, connect=10.0)
    request_headers = {
        "Content-Type": "application/json",
        "x-goog-api-key": GEMINI_API_KEY,
    }

    async with httpx.AsyncClient(timeout=timeout) as client:
        for attempt in range(GEMINI_MAX_RETRIES + 1):
            try:
                response = await client.post(
                    GEMINI_ENDPOINT,
                    json=request_body,
                    headers=request_headers,
                )
            except httpx.TimeoutException:
                cached_result = _return_cached()
                if cached_result is not None:
                    return cached_result
                raise PreferenceExtractionError("AI service timed out. Please try again.", 504)
            except httpx.RequestError as e:
                cached_result = _return_cached()
                if cached_result is not None:
                    return cached_result
                raise PreferenceExtractionError(f"Failed to connect to AI service: {e}", 503)

            if response.status_code == 429 and attempt < GEMINI_MAX_RETRIES:
                # Check cache first: return cached response immediately if available
                cached_result = _return_cached()
                if cached_result is not None:
                    return cached_result
                retry_after = _retry_after_seconds(response)
                if retry_after is not None:
                    delay = min(retry_after, GEMINI_MAX_RETRY_DELAY_SECONDS)
                else:
                    delay = min(
                        GEMINI_BASE_RETRY_DELAY_SECONDS * (2 ** attempt),
                        GEMINI_MAX_RETRY_DELAY_SECONDS,
                    )
                await asyncio.sleep(delay)
                continue

            # Non-retryable or exhausted retries: try cache, then raise
            cached_result = _return_cached()
            if cached_result is not None:
                return cached_result

            if response.status_code == 429:
                raise PreferenceExtractionError("AI service is rate limited. Please try again.", 429)
            if response.status_code >= 500:
                raise PreferenceExtractionError(
                    "AI service is temporarily unavailable. Please try again later.",
                    response.status_code,
                )
            if response.status_code != 200:
                raise PreferenceExtractionError(f"AI service error: {response.status_code} {response.text}", response.status_code)
            break  # HTTP 200: exit retry loop and proceed to JSON parsing

    try:
        data = response.json()
    except json.JSONDecodeError:
        cached_result = _return_cached()
        if cached_result is not None:
            return cached_result
        raise PreferenceExtractionError("Failed to parse HTTP response from AI service", 502)

    if not data.get("candidates") or not data["candidates"][0].get("content") or not data["candidates"][0]["content"].get("parts"):
        cached_result = _return_cached()
        if cached_result is not None:
            return cached_result
        raise PreferenceExtractionError("Invalid Gemini response structure")

    text = data["candidates"][0]["content"]["parts"][0].get("text")
    if not text:
        cached_result = _return_cached()
        if cached_result is not None:
            return cached_result
        raise PreferenceExtractionError("Empty Gemini response")

    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        cached_result = _return_cached()
        if cached_result is not None:
            return cached_result
        raise PreferenceExtractionError("Failed to parse Gemini JSON response")

    # Validate the parsed response before caching (API5: never cache invalid responses)
    result = _parse_extraction_response(parsed)
    # Only save validated responses to cache
    _gemini_cache.save(cache_key, parsed)

    return result

async def extract_preferences(
    supabase: Client,
    message: str,
    conversation_id: str | None = None,
    conversation_history: list[dict] | None = None,
) -> GeminiExtractionResult:
    # Primary: Direct Python-to-Gemini API for local demonstration
    # Supabase Edge Function is kept as a secondary option for future use
    try:
        return await _call_gemini_direct(message, conversation_id, conversation_history)
    except PreferenceExtractionError:
        raise
    except Exception as error:
        raise PreferenceExtractionError(f"Failed to connect to AI service: {error}")

    # SECONDARY (disabled): Supabase Edge Function - kept for future restoration
    # Uncomment and swap with above to re-enable Edge Function as primary:
    #
    # body = {"message": message}
    # if conversation_id is not None:
    #     body["conversation_id"] = conversation_id
    #
    # try:
    #     response = supabase.functions.invoke(
    #         "extract-preferences",
    #         {"body": body, "responseType": "json"},
    #     )
    #     return _parse_extraction_response(response)
    # except FunctionsHttpError as error:
    #     if error.status == 401:
    #         raise PreferenceExtractionError("Authentication required. Please sign in again.", 401)
    #     if error.status == 403:
    #         raise PreferenceExtractionError("Access denied.", 403)
    #     if error.status == 429:
    #         raise PreferenceExtractionError("AI service is rate limited. Please try again.", 429)
    #     if error.status >= 500:
    #         # Fall through to direct API fallback
    #         pass
    #     else:
    #         raise PreferenceExtractionError(f"AI service error: {error.message}", error.status)
    # except Exception:
    #     # Fall through to direct API fallback
    #     pass
    #
    # # Fallback: Call Gemini API directly
    # try:
    #     return await _call_gemini_direct(message)
    # except PreferenceExtractionError:
    #     raise
    # except Exception as error:
    #     raise PreferenceExtractionError(f"Failed to connect to AI service: {error}")


def _parse_extraction_response(response: object) -> GeminiExtractionResult:
    if not isinstance(response, dict):
        raise PreferenceExtractionError("Invalid response from AI service")

    required_fields = [
        "recognized_statement", "intent", "layer", "clarification_needed",
        "suggested_question", "assistant_reply", "gaps", "ambiguities", "extracted"
    ]
    for field in required_fields:
        if field not in response:
            raise PreferenceExtractionError(f"Missing field in AI response: {field}")

    recognized_statement = response["recognized_statement"]
    if not isinstance(recognized_statement, str):
        raise PreferenceExtractionError("Invalid recognized_statement")

    intent = response["intent"]
    if not isinstance(intent, str):
        raise PreferenceExtractionError("Invalid intent")

    layer = response["layer"]
    if not isinstance(layer, str):
        raise PreferenceExtractionError("Invalid layer")

    clarification_needed = response["clarification_needed"]
    if not isinstance(clarification_needed, bool):
        raise PreferenceExtractionError("Invalid clarification_needed")

    suggested_question = response["suggested_question"]
    if suggested_question is not None and not isinstance(suggested_question, str):
        raise PreferenceExtractionError("Invalid suggested_question")

    assistant_reply = response["assistant_reply"]
    if not isinstance(assistant_reply, str) or not assistant_reply.strip():
        raise PreferenceExtractionError("Missing or empty assistant_reply")

    gaps = _parse_gaps(response.get("gaps"))
    ambiguities = _parse_ambiguities(response.get("ambiguities"))
    extracted = _parse_extracted(response.get("extracted"))

    return GeminiExtractionResult(
        recognized_statement=recognized_statement,
        intent=intent,
        layer=layer,
        clarification_needed=clarification_needed,
        suggested_question=suggested_question,
        assistant_reply=assistant_reply,
        gaps=gaps,
        ambiguities=ambiguities,
        extracted=extracted,
    )


def _parse_gaps(gaps: object) -> tuple[Gap, ...]:
    if not isinstance(gaps, list):
        return ()
    result = []
    for gap in gaps:
        if not isinstance(gap, dict):
            continue
        gap_type = gap.get("type")
        description = gap.get("description")
        if gap_type in ("MISSING_PAIRWISE", "MISSING_CRITERIA", "MISSING_PAYMENT", "MISSING_INTENSITY", "MISSING_DIRECTION") and isinstance(description, str):
            result.append(Gap(type=gap_type, description=description))
    return tuple(result)


def _parse_ambiguities(ambiguities: object) -> tuple[Ambiguity, ...]:
    if not isinstance(ambiguities, list):
        return ()
    result = []
    for amb in ambiguities:
        if not isinstance(amb, dict):
            continue
        text = amb.get("text")
        interpretations = amb.get("possible_interpretations")
        if isinstance(text, str) and isinstance(interpretations, list):
            result.append(Ambiguity(text=text, possible_interpretations=tuple(str(i) for i in interpretations)))
    return tuple(result)


def _parse_extracted(extracted: object) -> ExtractedPreferences:
    if not isinstance(extracted, dict):
        return ExtractedPreferences(
            criteria={},
            payment_methods={},
            restrictions=(),
            negations=(),
            acceptances=(),
        )

    criteria = {}
    if isinstance(extracted.get("criteria"), dict):
        for key, value in extracted["criteria"].items():
            if value is None:
                criteria[key] = None
            elif isinstance(value, dict):
                criteria[key] = ExtractedCriteria(
                    type=str(value.get("type", "NONE")),
                    intensity=str(value.get("intensity", "UNSPECIFIED")),
                    related_to=value.get("related_to"),
                    direction=value.get("direction"),
                )

    payment_methods = {}
    if isinstance(extracted.get("payment_methods"), dict):
        for key, value in extracted["payment_methods"].items():
            if value is None:
                payment_methods[key] = None
            elif isinstance(value, dict):
                payment_methods[key] = ExtractedPaymentMethod(
                    type=str(value.get("type", "NONE")),
                    intensity=str(value.get("intensity", "UNSPECIFIED")),
                    related_to=value.get("related_to"),
                    direction=value.get("direction"),
                )

    restrictions = []
    if isinstance(extracted.get("restrictions"), list):
        for res in extracted["restrictions"]:
            if not isinstance(res, dict):
                continue
            res_type = res.get("type")
            raw = res.get("raw")
            if res_type == "DISTANCE_CAP" and isinstance(raw, str):
                value_km = res.get("value_km")
                if isinstance(value_km, (int, float)):
                    restrictions.append(Restriction(type="DISTANCE_CAP", value_km=float(value_km), method=None, raw=raw))
            elif res_type == "PAYMENT_EXCLUSION" and isinstance(raw, str):
                method = res.get("method")
                if isinstance(method, str):
                    restrictions.append(Restriction(type="PAYMENT_EXCLUSION", value_km=None, method=method, raw=raw))

    negations = []
    if isinstance(extracted.get("negations"), list):
        for neg in extracted["negations"]:
            if not isinstance(neg, dict):
                continue
            method = neg.get("method")
            raw = neg.get("raw")
            if isinstance(method, str) and isinstance(raw, str):
                negations.append(Negation(method=method, raw=raw))

    acceptances = []
    if isinstance(extracted.get("acceptances"), list):
        for acc in extracted["acceptances"]:
            if not isinstance(acc, dict):
                continue
            method = acc.get("method")
            raw = acc.get("raw")
            if isinstance(method, str) and isinstance(raw, str):
                acceptances.append(Acceptance(method=method, raw=raw))

    return ExtractedPreferences(
        criteria=criteria,
        payment_methods=payment_methods,
        restrictions=tuple(restrictions),
        negations=tuple(negations),
        acceptances=tuple(acceptances),
    )


def gemini_result_to_parsed_preference(result: GeminiExtractionResult):
    from .preference_parser import ParsedPreference, CRITERIA_TEMPLATE_MAP, PAYMENT_TEMPLATE_MAP

    criteria_judgments: dict[tuple[str, str], float] = {}
    payment_judgments: dict[tuple[str, str], float] = {}

    has_criteria_prefs = any(v is not None for v in result.extracted.criteria.values())
    has_payment_prefs = any(v is not None for v in result.extracted.payment_methods.values())

    if has_criteria_prefs:
        for criterion_id, criteria_val in result.extracted.criteria.items():
            if criteria_val is not None and criteria_val.type in ("EXPLICIT", "RELATIVE"):
                pass

    template_id = "C16"
    payment_template_id = "P16"

    criteria_template = CRITERIA_TEMPLATE_MAP.get(template_id)
    payment_template = PAYMENT_TEMPLATE_MAP.get(payment_template_id)

    if criteria_template is not None:
        criteria_judgments = criteria_template.judgments
    if payment_template is not None:
        payment_judgments = payment_template.judgments

    needs_clarification = result.clarification_needed
    clarification_reason = result.suggested_question if result.clarification_needed else None

    matched_keywords = list(result.gaps) + [a.text for a in result.ambiguities]

    return ParsedPreference(
        criteria_template_id=template_id,
        payment_template_id=payment_template_id,
        criteria_judgments=criteria_judgments,
        payment_judgments=payment_judgments,
        criteria_confidence=0.7 if has_criteria_prefs else 0.3,
        payment_confidence=0.7 if has_payment_prefs else 0.3,
        matched_keywords=matched_keywords,
        language_detected="en",
        needs_clarification=needs_clarification,
        clarification_reason=clarification_reason,
        criteria_preference_type="explicit" if has_criteria_prefs else "none",
        payment_preference_type="explicit" if has_payment_prefs else "none",
    )


# ============================================================
# STAGE 2: Interview Answer Interpretation
# ============================================================

INTERVIEW_INTENT_PROMPT = """You are an agricultural selling assistant for Filipino farmers.
The farmer is answering a specific guided interview question about their buyer preferences.
Your job is to interpret their natural language response and map it to the structured answer format.

CURRENT QUESTION CONTEXT:
- Question ID: {question_id}
- Layer: {layer}
- Comparing: {left_label} vs {right_label}
- Question text: {question_text}

VALID DIRECTIONS: "LEFT", "RIGHT", "EQUAL"
VALID INTENSITIES: "EQUAL", "SLIGHT", "MODERATE", "STRONG", "VERY_STRONG", "EXTREME"

RULES:
1. Analyze the farmer's response to determine:
   - Which option they prefer (LEFT, RIGHT, or EQUAL)
   - How strong their preference is (SLIGHT, MODERATE, STRONG, VERY_STRONG, EXTREME, or EQUAL)

2. LANGUAGE CONSISTENCY: Reply in the SAME LANGUAGE as the farmer's message (English, Filipino/Tagalog, Bikol, Rinconada).

3. INTERPRETATION GUIDANCE:
   - "mas gusto ko", "prefer", "better", "higher", "more important" -> direction toward that option
   - "pareho", "equal", "same", "both same" -> EQUAL
   - "kaunti lang", "slight", "a little", "slightly" -> SLIGHT
   - "medyo", "moderate", "somewhat" -> MODERATE
   - "malaki", "strong", "much more", "significantly" -> STRONG
   - "napakalaki", "very strong", "much much more" -> VERY_STRONG
   - "sobra", "extreme", "overwhelmingly" -> EXTREME

4. Return ONLY valid JSON matching this structure:
{{
  "direction": "LEFT" | "RIGHT" | "EQUAL",
  "intensity": "EQUAL" | "SLIGHT" | "MODERATE" | "STRONG" | "VERY_STRONG" | "EXTREME",
  "confidence": 0.0-1.0,
  "assistant_reply": "Natural conversational response in the farmer's language acknowledging their answer and transitioning to next question",
  "reasoning": "Brief explanation of how you interpreted their response"
}}

5. Do NOT include any forbidden fields (weights, rankings, saaty, pairwise, matrix, cr, consistency_ratio).
6. The assistant_reply should be conversational and natural, NOT robotic.
7. Confidence should reflect how clear the farmer's intent was (0.9+ for clear, 0.5-0.8 for ambiguous, <0.5 for unclear).
"""

INTERVIEW_RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "direction": {"type": "string", "enum": ["LEFT", "RIGHT", "EQUAL"]},
        "intensity": {"type": "string", "enum": ["EQUAL", "SLIGHT", "MODERATE", "STRONG", "VERY_STRONG", "EXTREME"]},
        "confidence": {"type": "number", "minimum": 0.0, "maximum": 1.0},
        "assistant_reply": {"type": "string"},
        "reasoning": {"type": "string"},
    },
    "required": ["direction", "intensity", "confidence", "assistant_reply", "reasoning"],
}


@dataclass(frozen=True)
class InterviewInterpretationResult:
    direction: str
    intensity: str
    confidence: float
    assistant_reply: str
    reasoning: str
    is_cached: bool = False
    cached_at: str | None = None


class InterviewInterpretationError(Exception):
    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status


async def interpret_interview_answer(
    question_id: str,
    layer: str,
    left_label: str,
    right_label: str,
    question_text: str,
    farmer_message: str,
    conversation_history: list[dict] | None = None,
) -> InterviewInterpretationResult:
    """
    Interpret the farmer's answer to a guided interview question.
    
    Python remains authoritative for:
    - Interview progression and validation
    - Template matching
    - Completion determination
    
    Gemini only interprets the current answer to structured format.

    On API failure, attempts to return a previously cached response
    (API5). Never overwrites a valid cache with an unsuccessful,
    empty, malformed, or invalid response.
    """
    # Cache key includes question_id, farmer_message, and conversation
    # history so interpretations from different contexts never collide.
    cache_key = _interview_cache_key(question_id, farmer_message, conversation_history)

    def _return_cached() -> InterviewInterpretationResult | None:
        cached = _gemini_cache.load(cache_key)
        if cached is None:
            return None
        result = _parse_interview_interpretation(cached.response_data)
        return InterviewInterpretationResult(
            direction=result.direction,
            intensity=result.intensity,
            confidence=result.confidence,
            assistant_reply=result.assistant_reply,
            reasoning=result.reasoning,
            is_cached=True,
            cached_at=cached.timestamp,
        )

    if not GEMINI_API_KEY or GEMINI_API_KEY == "your_gemini_api_key_here":
        cached_result = _return_cached()
        if cached_result is not None:
            return cached_result
        raise InterviewInterpretationError("GEMINI_API_KEY not configured. Please set it in .env file.", 503)

    import httpx

    # Build prompt with question context
    prompt = INTERVIEW_INTENT_PROMPT.format(
        question_id=question_id,
        layer=layer,
        left_label=left_label,
        right_label=right_label,
        question_text=question_text,
    )

    # Build conversation history for context
    history_parts = []
    if conversation_history:
        for msg in conversation_history:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            if content:
                history_parts.append({"role": role, "parts": [{"text": content}]})

    request_body = {
        "contents": [
            {
                "role": "user",
                "parts": [
                    {"text": prompt},
                ]
            },
            *history_parts,
            {
                "role": "user",
                "parts": [
                    {"text": f'Farmer response: "{farmer_message}"'}
                ]
            }
        ],
        "generationConfig": {
            "responseMimeType": "application/json",
            "responseSchema": INTERVIEW_RESPONSE_SCHEMA,
            "temperature": 0.1,
            "maxOutputTokens": 1024
        }
    }

    timeout = httpx.Timeout(30.0, connect=10.0)
    request_headers = {
        "Content-Type": "application/json",
        "x-goog-api-key": GEMINI_API_KEY,
    }

    async with httpx.AsyncClient(timeout=timeout) as client:
        for attempt in range(GEMINI_MAX_RETRIES + 1):
            try:
                response = await client.post(
                    GEMINI_ENDPOINT,
                    json=request_body,
                    headers=request_headers,
                )
            except httpx.TimeoutException:
                cached_result = _return_cached()
                if cached_result is not None:
                    return cached_result
                raise InterviewInterpretationError("AI service timed out. Please try again.", 504)
            except httpx.RequestError as e:
                cached_result = _return_cached()
                if cached_result is not None:
                    return cached_result
                raise InterviewInterpretationError(f"Failed to connect to AI service: {e}", 503)

            if response.status_code == 429 and attempt < GEMINI_MAX_RETRIES:
                # Check cache first: return cached response immediately if available
                cached_result = _return_cached()
                if cached_result is not None:
                    return cached_result
                retry_after = _retry_after_seconds(response)
                if retry_after is not None:
                    delay = min(retry_after, GEMINI_MAX_RETRY_DELAY_SECONDS)
                else:
                    delay = min(
                        GEMINI_BASE_RETRY_DELAY_SECONDS * (2 ** attempt),
                        GEMINI_MAX_RETRY_DELAY_SECONDS,
                    )
                await asyncio.sleep(delay)
                continue

            # Non-retryable or exhausted retries: try cache, then raise
            cached_result = _return_cached()
            if cached_result is not None:
                return cached_result

            if response.status_code == 429:
                raise InterviewInterpretationError("AI service is rate limited. Please try again.", 429)
            if response.status_code >= 500:
                raise InterviewInterpretationError(
                    "AI service is temporarily unavailable. Please try again later.",
                    response.status_code,
                )
            if response.status_code != 200:
                raise InterviewInterpretationError(f"AI service error: {response.status_code} {response.text}", response.status_code)
            break  # HTTP 200: exit retry loop and proceed to JSON parsing

    try:
        data = response.json()
    except json.JSONDecodeError:
        cached_result = _return_cached()
        if cached_result is not None:
            return cached_result
        raise InterviewInterpretationError("Failed to parse HTTP response from AI service", 502)

    if not data.get("candidates") or not data["candidates"][0].get("content") or not data["candidates"][0]["content"].get("parts"):
        cached_result = _return_cached()
        if cached_result is not None:
            return cached_result
        raise InterviewInterpretationError("Invalid Gemini response structure")

    text = data["candidates"][0]["content"]["parts"][0].get("text")
    if not text:
        cached_result = _return_cached()
        if cached_result is not None:
            return cached_result
        raise InterviewInterpretationError("Empty Gemini response")

    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        cached_result = _return_cached()
        if cached_result is not None:
            return cached_result
        raise InterviewInterpretationError("Failed to parse Gemini JSON response")

    # Validate the parsed response before caching (API5: never cache invalid responses)
    result = _parse_interview_interpretation(parsed)
    # Only save validated responses to cache
    _gemini_cache.save(cache_key, parsed)

    return result


def _parse_interview_interpretation(response: object) -> InterviewInterpretationResult:
    if not isinstance(response, dict):
        raise InterviewInterpretationError("Invalid response from AI service")

    required_fields = ["direction", "intensity", "confidence", "assistant_reply", "reasoning"]
    for field in required_fields:
        if field not in response:
            raise InterviewInterpretationError(f"Missing field in AI response: {field}")

    direction = response["direction"]
    if direction not in ("LEFT", "RIGHT", "EQUAL"):
        raise InterviewInterpretationError(f"Invalid direction: {direction}")

    intensity = response["intensity"]
    valid_intensities = ("EQUAL", "SLIGHT", "MODERATE", "STRONG", "VERY_STRONG", "EXTREME")
    if intensity not in valid_intensities:
        raise InterviewInterpretationError(f"Invalid intensity: {intensity}")

    confidence = response["confidence"]
    if not isinstance(confidence, (int, float)) or confidence < 0.0 or confidence > 1.0:
        raise InterviewInterpretationError(f"Invalid confidence: {confidence}")

    assistant_reply = response["assistant_reply"]
    if not isinstance(assistant_reply, str) or not assistant_reply.strip():
        raise InterviewInterpretationError("Missing or empty assistant_reply")

    reasoning = response["reasoning"]
    if not isinstance(reasoning, str):
        raise InterviewInterpretationError("Invalid reasoning")

    return InterviewInterpretationResult(
        direction=direction,
        intensity=intensity,
        confidence=float(confidence),
        assistant_reply=assistant_reply,
        reasoning=reasoning,
    )