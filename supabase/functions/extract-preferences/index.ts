// Edge Function: extract-preferences
// Extracts farmer preferences from natural language using Gemini API

const GEMINI_MODEL = "gemini-3.5-flash-lite";
const GEMINI_ENDPOINT = `https://generativelanguage.googleapis.com/v1beta/models/${GEMINI_MODEL}:generateContent`;

function getGeminiApiKey(): string | undefined {
  return Deno.env.get("GEMINI_API_KEY");
}

const VALID_INTENTS = [
  "EXPLICIT_PREFERENCE", "RELATIVE_PREFERENCE", "EQUALITY",
  "ACCEPTANCE", "RESTRICTION", "NEGATION", "MENTION",
  "AMBIGUOUS", "CORRECTION"
] as const;

const VALID_LAYERS = ["CRITERIA", "PAYMENT_METHODS", "BOTH"] as const;
const VALID_TYPES = ["EXPLICIT", "RELATIVE", "EQUALITY", "MENTION", "NONE"] as const;
const VALID_INTENSITIES = ["SLIGHT", "MODERATE", "STRONG", "VERY_STRONG", "UNSPECIFIED"] as const;
const VALID_DIRECTIONS = ["GREATER", "LESS", "EQUAL"] as const;

const FORBIDDEN_FIELDS = ["weights", "rankings", "saaty", "pairwise", "matrix", "cr", "consistency_ratio"];

const CRITERIA_TEMPLATES = [
  "offered_price", "payment_reliability", "buyer_reputation",
  "distance_to_buyer", "organic_certification", "crop_quality",
  "harvest_timing", "contract_flexibility", "market_access",
  "input_supply", "technical_support", "post_harvest_services"
];

const PAYMENT_TEMPLATES = [
  "cash_upon_weighing", "bank_transfer_24h", "bank_transfer_48h",
  "bank_transfer_7d", "mobile_money", "partial_advance",
  "installment_30d", "installment_60d", "barter_trade", "check_payment"
];

const PROMPT_TEMPLATE = `You are an agricultural preference extraction assistant for Filipino farmers.
Extract structured preferences from the farmer's message AND provide a natural conversational reply.

VALID CRITERIA (exactly these 12): ${CRITERIA_TEMPLATES.join(", ")}
VALID PAYMENT METHODS (exactly these 10): ${PAYMENT_TEMPLATES.join(", ")}

VALID INTENTS: ${VALID_INTENTS.join(", ")}
VALID LAYERS: ${VALID_LAYERS.join(", ")}
VALID TYPES: ${VALID_TYPES.join(", ")}
VALID INTENSITIES: ${VALID_INTENSITIES.join(", ")}
VALID DIRECTIONS: ${VALID_DIRECTIONS.join(", ")}

FORBIDDEN - NEVER include these fields: ${FORBIDDEN_FIELDS.join(", ")}

Return ONLY valid JSON matching this structure:
{
  "recognized_statement": "string - the original message",
  "intent": "one of VALID_INTENTS",
  "layer": "one of VALID_LAYERS",
  "clarification_needed": boolean,
  "suggested_question": "string or null",
  "assistant_reply": "string - natural conversational response in English or Filipino/Tagalog acknowledging what the farmer said",
  "gaps": [{"type": "MISSING_PAIRWISE|MISSING_CRITERIA|MISSING_PAYMENT|MISSING_INTENSITY|MISSING_DIRECTION", "description": "string"}],
  "ambiguities": [{"text": "string", "possible_interpretations": ["string"]}],
  "extracted": {
    "criteria": {
      "offered_price": {"type": "one of VALID_TYPES", "intensity": "one of VALID_INTENSITIES", "related_to": "criteria key or null", "direction": "one of VALID_DIRECTIONS or null"},
      ...
    },
    "payment_methods": {
      "cash_upon_weighing": {"type": "one of VALID_TYPES", "intensity": "one of VALID_INTENSITIES", "related_to": "payment key or null", "direction": "one of VALID_DIRECTIONS or null"},
      ...
    },
    "restrictions": [{"type": "DISTANCE_CAP", "value_km": number, "raw": "string"} | {"type": "PAYMENT_EXCLUSION", "method": "payment key", "raw": "string"}],
    "negations": [{"method": "payment key", "raw": "string"}],
    "acceptances": [{"method": "payment key", "raw": "string"}]
  }
}

Rules for assistant_reply:
- Generate a natural, conversational response acknowledging what the farmer said
- Use English or Filipino/Tagalog naturally (match the farmer's language)
- When clarification_needed=true: ask a relevant follow-up question in assistant_reply
- When clarification_needed=false: respond naturally without inventing additional preferences
- Do NOT use hardcoded or scripted responses
- Do NOT generate template IDs, Saaty judgments, weights, rankings, or consistency ratios
- Do NOT calculate distances or invent buyer information

Rules for extraction:
- Only include criteria/payment_methods that are mentioned or implied
- Unspecified preferences remain null/absent - DO NOT infer
- For MENTION intent: type="MENTION", intensity="UNSPECIFIED", related_to=null, direction=null
- For RESTRICTION: add to restrictions array with raw quote
- For NEGATION: add to negations array with raw quote
- For ACCEPTANCE: add to acceptances array with raw quote
- Distance cap: value_km must be > 0
- Payment exclusion: method must be valid payment key
- NEVER generate weights, rankings, saaty, pairwise, matrix, cr, or consistency_ratio
- Use null for unspecified related_to and direction
- All 12 criteria and 10 payment_methods keys must be present in output (with null/empty values if not mentioned)`;

interface ExtractRequest {
  message: string;
  conversation_id?: string;
}

interface ValidationResult {
  valid: boolean;
  data?: ExtractRequest;
  error?: string;
}

interface ExtractedCriteria {
  type: string;
  intensity: string;
  related_to: string | null;
  direction: string | null;
}

interface ExtractedPayment {
  type: string;
  intensity: string;
  related_to: string | null;
  direction: string | null;
}

interface Restriction {
  type: "DISTANCE_CAP" | "PAYMENT_EXCLUSION";
  value_km?: number;
  method?: string;
  raw: string;
}

interface Negation {
  method: string;
  raw: string;
}

interface Acceptance {
  method: string;
  raw: string;
}

interface Gap {
  type: "MISSING_PAIRWISE" | "MISSING_CRITERIA" | "MISSING_PAYMENT" | "MISSING_INTENSITY" | "MISSING_DIRECTION";
  description: string;
}

interface Ambiguity {
  text: string;
  possible_interpretations: string[];
}

interface ExtractedData {
  criteria: Record<string, ExtractedCriteria | null>;
  payment_methods: Record<string, ExtractedPayment | null>;
  restrictions: Restriction[];
  negations: Negation[];
  acceptances: Acceptance[];
}

interface GeminiResponse {
  recognized_statement: string;
  intent: string;
  layer: string;
  clarification_needed: boolean;
  suggested_question: string | null;
  assistant_reply: string;
  gaps: Gap[];
  ambiguities: Ambiguity[];
  extracted: ExtractedData;
}

function validateRequest(body: unknown): ValidationResult {
  if (typeof body !== "object" || body === null) {
    return { valid: false, error: "Request must be object" };
  }
  const b = body as Record<string, unknown>;
  if (typeof b.message !== "string" || b.message.trim() === "") {
    return { valid: false, error: "Message must be non-empty string" };
  }
  if (b.message.length > 2000) {
    return { valid: false, error: "Message too long (max 2000 chars)" };
  }
  if (b.conversation_id !== undefined && typeof b.conversation_id !== "string") {
    return { valid: false, error: "conversation_id must be string if provided" };
  }
  return { valid: true, data: { message: b.message.trim(), conversation_id: b.conversation_id as string | undefined } };
}

function validateResponseStructure(response: unknown): { valid: boolean; data?: GeminiResponse; error?: string } {
  const r = response as Record<string, unknown>;
  
  if (typeof r.recognized_statement !== "string") {
    return { valid: false, error: "Missing recognized_statement" };
  }
  if (!VALID_INTENTS.includes(r.intent as typeof VALID_INTENTS[number])) {
    return { valid: false, error: `Invalid intent: ${r.intent}` };
  }
  if (!VALID_LAYERS.includes(r.layer as typeof VALID_LAYERS[number])) {
    return { valid: false, error: `Invalid layer: ${r.layer}` };
  }
  if (typeof r.clarification_needed !== "boolean") {
    return { valid: false, error: "Missing clarification_needed" };
  }
  if (r.clarification_needed && (!r.suggested_question || typeof r.suggested_question !== "string" || r.suggested_question.trim() === "")) {
    return { valid: false, error: "clarification_needed=true requires suggested_question" };
  }
  if (typeof r.assistant_reply !== "string" || r.assistant_reply.trim() === "") {
    return { valid: false, error: "Missing or empty assistant_reply" };
  }
  if (!Array.isArray(r.gaps)) {
    return { valid: false, error: "Missing gaps array" };
  }
  for (const gap of r.gaps) {
    const g = gap as Record<string, unknown>;
    if (!["MISSING_PAIRWISE", "MISSING_CRITERIA", "MISSING_PAYMENT", "MISSING_INTENSITY", "MISSING_DIRECTION"].includes(g.type as string)) {
      return { valid: false, error: `Invalid gap type: ${g.type}` };
    }
    if (typeof g.description !== "string") {
      return { valid: false, error: "Gap missing description" };
    }
  }
  if (!Array.isArray(r.ambiguities)) {
    return { valid: false, error: "Missing ambiguities array" };
  }
  for (const amb of r.ambiguities) {
    const a = amb as Record<string, unknown>;
    if (typeof a.text !== "string" || !Array.isArray(a.possible_interpretations)) {
      return { valid: false, error: "Invalid ambiguity structure" };
    }
  }
  if (!r.extracted || typeof r.extracted !== "object") {
    return { valid: false, error: "Missing extracted object" };
  }
  const ext = r.extracted as Record<string, unknown>;
  if (!ext.criteria || typeof ext.criteria !== "object") {
    return { valid: false, error: "Missing criteria" };
  }
  if (!ext.payment_methods || typeof ext.payment_methods !== "object") {
    return { valid: false, error: "Missing payment_methods" };
  }
  
  // Validate criteria structure
  for (const [key, val] of Object.entries(ext.criteria as Record<string, unknown>)) {
    if (!CRITERIA_TEMPLATES.includes(key)) {
      return { valid: false, error: `Invalid criteria key: ${key}` };
    }
    if (val !== null) {
      const v = val as Record<string, unknown>;
      if (!VALID_TYPES.includes(v.type as typeof VALID_TYPES[number])) {
        return { valid: false, error: `Invalid type for ${key}: ${v.type}` };
      }
      if (!VALID_INTENSITIES.includes(v.intensity as typeof VALID_INTENSITIES[number])) {
        return { valid: false, error: `Invalid intensity for ${key}: ${v.intensity}` };
      }
      if (v.related_to !== null && v.related_to !== undefined && !CRITERIA_TEMPLATES.includes(v.related_to as string)) {
        return { valid: false, error: `Invalid related_to for ${key}: ${v.related_to}` };
      }
      if (v.direction !== null && v.direction !== undefined && !VALID_DIRECTIONS.includes(v.direction as typeof VALID_DIRECTIONS[number])) {
        return { valid: false, error: `Invalid direction for ${key}: ${v.direction}` };
      }
    }
  }
  
  // Validate payment_methods structure
  for (const [key, val] of Object.entries(ext.payment_methods as Record<string, unknown>)) {
    if (!PAYMENT_TEMPLATES.includes(key)) {
      return { valid: false, error: `Invalid payment_methods key: ${key}` };
    }
    if (val !== null) {
      const v = val as Record<string, unknown>;
      if (!VALID_TYPES.includes(v.type as typeof VALID_TYPES[number])) {
        return { valid: false, error: `Invalid type for ${key}: ${v.type}` };
      }
      if (!VALID_INTENSITIES.includes(v.intensity as typeof VALID_INTENSITIES[number])) {
        return { valid: false, error: `Invalid intensity for ${key}: ${v.intensity}` };
      }
      if (v.related_to !== null && v.related_to !== undefined && !PAYMENT_TEMPLATES.includes(v.related_to as string)) {
        return { valid: false, error: `Invalid related_to for ${key}: ${v.related_to}` };
      }
      if (v.direction !== null && v.direction !== undefined && !VALID_DIRECTIONS.includes(v.direction as typeof VALID_DIRECTIONS[number])) {
        return { valid: false, error: `Invalid direction for ${key}: ${v.direction}` };
      }
    }
  }
  
  // Validate restrictions
  if (!Array.isArray(ext.restrictions)) {
    return { valid: false, error: "Missing restrictions array" };
  }
  for (const res of ext.restrictions) {
    const rs = res as Record<string, unknown>;
    if (rs.type === "DISTANCE_CAP") {
      if (typeof rs.value_km !== "number" || rs.value_km <= 0) {
        return { valid: false, error: "DISTANCE_CAP requires value_km > 0" };
      }
    } else if (rs.type === "PAYMENT_EXCLUSION") {
      if (!PAYMENT_TEMPLATES.includes(rs.method as string)) {
        return { valid: false, error: `Invalid payment exclusion method: ${rs.method}` };
      }
    } else {
      return { valid: false, error: `Invalid restriction type: ${rs.type}` };
    }
    if (typeof rs.raw !== "string") {
      return { valid: false, error: "Restriction missing raw" };
    }
  }
  
  // Validate negations
  if (!Array.isArray(ext.negations)) {
    return { valid: false, error: "Missing negations array" };
  }
  for (const neg of ext.negations) {
    const n = neg as Record<string, unknown>;
    if (!PAYMENT_TEMPLATES.includes(n.method as string)) {
      return { valid: false, error: `Invalid negation method: ${n.method}` };
    }
    if (typeof n.raw !== "string") {
      return { valid: false, error: "Negation missing raw" };
    }
  }
  
  // Validate acceptances
  if (!Array.isArray(ext.acceptances)) {
    return { valid: false, error: "Missing acceptances array" };
  }
  for (const acc of ext.acceptances) {
    const a = acc as Record<string, unknown>;
    if (!PAYMENT_TEMPLATES.includes(a.method as string)) {
      return { valid: false, error: `Invalid acceptance method: ${a.method}` };
    }
    if (typeof a.raw !== "string") {
      return { valid: false, error: "Acceptance missing raw" };
    }
  }
  
  // Check forbidden fields
  for (const field of FORBIDDEN_FIELDS) {
    if (field in r) {
      return { valid: false, error: `Forbidden field in AI response: ${field}` };
    }
  }
  
  return { valid: true, data: response as GeminiResponse };
}

function buildDefaultResponse(message: string): GeminiResponse {
  const criteria: Record<string, ExtractedCriteria | null> = {};
  for (const key of CRITERIA_TEMPLATES) {
    criteria[key] = null;
  }
  const payment_methods: Record<string, ExtractedPayment | null> = {};
  for (const key of PAYMENT_TEMPLATES) {
    payment_methods[key] = null;
  }
  return {
    recognized_statement: message,
    intent: "MENTION",
    layer: "BOTH",
    clarification_needed: false,
    suggested_question: null,
    assistant_reply: "Salamat sa iyong mensahe. Paano ko maaaring matulungan ka sa pagbebenta ng inyong ani?",
    gaps: [],
    ambiguities: [],
    extracted: {
      criteria,
      payment_methods,
      restrictions: [],
      negations: [],
      acceptances: []
    }
  };
}

const GEMINI_RESPONSE_SCHEMA = {
  type: "object",
  properties: {
    recognized_statement: { type: "string" },
    intent: { type: "string", enum: VALID_INTENTS },
    layer: { type: "string", enum: VALID_LAYERS },
    clarification_needed: { type: "boolean" },
    suggested_question: { type: ["string", "null"] },
    assistant_reply: { type: "string" },
    gaps: {
      type: "array",
      items: {
        type: "object",
        properties: {
          type: { type: "string", enum: ["MISSING_PAIRWISE", "MISSING_CRITERIA", "MISSING_PAYMENT", "MISSING_INTENSITY", "MISSING_DIRECTION"] },
          description: { type: "string" }
        },
        required: ["type", "description"]
      }
    },
    ambiguities: {
      type: "array",
      items: {
        type: "object",
        properties: {
          text: { type: "string" },
          possible_interpretations: { type: "array", items: { type: "string" } }
        },
        required: ["text", "possible_interpretations"]
      }
    },
    extracted: {
      type: "object",
      properties: {
        criteria: {
          type: "object",
          properties: Object.fromEntries(CRITERIA_TEMPLATES.map(key => [
            key,
            {
              type: ["object", "null"],
              properties: {
                type: { type: "string", enum: VALID_TYPES },
                intensity: { type: "string", enum: VALID_INTENSITIES },
                related_to: { type: ["string", "null"], enum: [...CRITERIA_TEMPLATES, null] },
                direction: { type: ["string", "null"], enum: [...VALID_DIRECTIONS, null] }
              },
              required: ["type", "intensity", "related_to", "direction"]
            }
          ]))
        },
        payment_methods: {
          type: "object",
          properties: Object.fromEntries(PAYMENT_TEMPLATES.map(key => [
            key,
            {
              type: ["object", "null"],
              properties: {
                type: { type: "string", enum: VALID_TYPES },
                intensity: { type: "string", enum: VALID_INTENSITIES },
                related_to: { type: ["string", "null"], enum: [...PAYMENT_TEMPLATES, null] },
                direction: { type: ["string", "null"], enum: [...VALID_DIRECTIONS, null] }
              },
              required: ["type", "intensity", "related_to", "direction"]
            }
          ]))
        },
        restrictions: {
          type: "array",
          items: {
            type: "object",
            properties: {
              type: { type: "string", enum: ["DISTANCE_CAP", "PAYMENT_EXCLUSION"] },
              value_km: { type: "number" },
              method: { type: "string", enum: PAYMENT_TEMPLATES },
              raw: { type: "string" }
            },
            required: ["type", "raw"]
          }
        },
        negations: {
          type: "array",
          items: {
            type: "object",
            properties: {
              method: { type: "string", enum: PAYMENT_TEMPLATES },
              raw: { type: "string" }
            },
            required: ["method", "raw"]
          }
        },
        acceptances: {
          type: "array",
          items: {
            type: "object",
            properties: {
              method: { type: "string", enum: PAYMENT_TEMPLATES },
              raw: { type: "string" }
            },
            required: ["method", "raw"]
          }
        }
      },
      required: ["criteria", "payment_methods", "restrictions", "negations", "acceptances"]
    }
  },
  required: ["recognized_statement", "intent", "layer", "clarification_needed", "suggested_question", "assistant_reply", "gaps", "ambiguities", "extracted"]
} as const;

async function callGeminiAPI(message: string): Promise<GeminiResponse> {
  const GEMINI_API_KEY = getGeminiApiKey();
  if (!GEMINI_API_KEY) {
    console.error("[extract-preferences] GEMINI_API_KEY not configured");
    throw new Error("GEMINI_API_KEY not configured");
  }

  console.log("[extract-preferences] Calling Gemini API", { messageLength: message.length });

  const requestBody = {
    contents: [
      {
        role: "user",
        parts: [
          { text: PROMPT_TEMPLATE },
          { text: `Farmer message: "${message}"` }
        ]
      }
    ],
      generationConfig: {
        responseMimeType: "application/json",
        responseSchema: GEMINI_RESPONSE_SCHEMA,
        temperature: 0.1,
        maxOutputTokens: 2048
      }
  };

  const controller = new AbortController();
  const timeoutMs = 45000;
  const timeoutId = setTimeout(() => controller.abort(), timeoutMs);

  let response: Response;
  try {
    console.log("[extract-preferences] Sending request to Gemini", { timeoutMs });
    response = await fetch(`${GEMINI_ENDPOINT}?key=${GEMINI_API_KEY}`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json"
      },
      body: JSON.stringify(requestBody),
      signal: controller.signal
    });
    console.log("[extract-preferences] Received response from Gemini", { status: response.status });

    if (!response.ok) {
      const errorText = await response.text();
      console.error("[extract-preferences] Gemini API error response", { status: response.status, error: errorText });
      if (response.status === 429) {
        throw new Error("GEMINI_RATE_LIMIT");
      }
      if (response.status >= 500) {
        throw new Error("GEMINI_SERVER_ERROR");
      }
      throw new Error(`Gemini API error: ${response.status} ${errorText}`);
    }

    let data: unknown;
    try {
      data = await response.json();
      console.log("[extract-preferences] Parsed Gemini response JSON");
    } catch (error) {
      console.error("[extract-preferences] Failed to parse Gemini response as JSON", { error: String(error) });
      throw new Error("Invalid Gemini response structure");
    }
    
    if (!data || typeof data !== "object" || !data.candidates || !data.candidates[0] || !data.candidates[0].content || !data.candidates[0].content.parts) {
      console.error("[extract-preferences] Invalid Gemini response structure", { data });
      throw new Error("Invalid Gemini response structure");
    }

    const text = data.candidates[0].content.parts[0]?.text;
    if (!text) {
      console.error("[extract-preferences] Empty Gemini response text");
      throw new Error("Empty Gemini response");
    }

    let parsed: unknown;
    try {
      parsed = JSON.parse(text);
      console.log("[extract-preferences] Parsed Gemini response text as JSON");
    } catch (error) {
      console.error("[extract-preferences] Failed to parse Gemini response text as JSON", { error: String(error), text: text.slice(0, 200) });
      throw new Error("Failed to parse Gemini JSON response");
    }

    const validation = validateResponseStructure(parsed);
    if (!validation.valid) {
      console.error("[extract-preferences] Gemini response validation failed", { error: validation.error });
      throw new Error(`Gemini response validation failed: ${validation.error}`);
    }

    console.log("[extract-preferences] Gemini API call successful");
    return validation.data!;
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      console.error("[extract-preferences] Gemini API timeout", { timeoutMs });
      throw new Error("GEMINI_TIMEOUT");
    }
    console.error("[extract-preferences] Gemini API fetch failed", { error: String(error) });
    throw new Error(`Gemini API network error: ${error instanceof Error ? error.message : String(error)}`);
  } finally {
    clearTimeout(timeoutId);
  }
}

export async function handler(req: Request): Promise<Response> {
  const requestId = crypto.randomUUID().slice(0, 8);
  console.log("[extract-preferences] Request started", { requestId, method: req.method });

  // Handle CORS
  if (req.method === "OPTIONS") {
    return new Response(null, {
      status: 204,
      headers: {
        "Access-Control-Allow-Origin": "*",
        "Access-Control-Allow-Methods": "POST, OPTIONS",
        "Access-Control-Allow-Headers": "Content-Type, Authorization"
      }
    });
  }

  if (req.method !== "POST") {
    return new Response(JSON.stringify({ error: "Method not allowed" }), {
      status: 405,
      headers: { "Content-Type": "application/json" }
    });
  }

  let body: unknown;
  try {
    body = await req.json();
  } catch {
    return new Response(JSON.stringify({ error: "Invalid JSON" }), {
      status: 400,
      headers: { "Content-Type": "application/json" }
    });
  }

  const validation = validateRequest(body);
  if (!validation.valid) {
    console.warn("[extract-preferences] Invalid request", { requestId, error: validation.error });
    return new Response(JSON.stringify({ error: validation.error }), {
      status: 400,
      headers: { "Content-Type": "application/json" }
    });
  }

  try {
    console.log("[extract-preferences] Processing message", { requestId, messageLength: validation.data!.message.length });
    const result = await callGeminiAPI(validation.data!.message);
    console.log("[extract-preferences] Request completed successfully", { requestId });
    
    return new Response(JSON.stringify(result), {
      status: 200,
      headers: {
        "Content-Type": "application/json",
        "Access-Control-Allow-Origin": "*"
      }
    });
  } catch (error) {
    const message = error instanceof Error ? error.message : "Unknown error";
    console.error("[extract-preferences] Request failed", { requestId, error: message });
    
    if (message === "GEMINI_API_KEY not configured") {
      return new Response(JSON.stringify({ error: "AI service not configured" }), {
        status: 503,
        headers: { "Content-Type": "application/json" }
      });
    }
    if (message === "GEMINI_RATE_LIMIT") {
      return new Response(JSON.stringify({ error: "AI service rate limited, please try again" }), {
        status: 429,
        headers: { "Content-Type": "application/json" }
      });
    }
    if (message === "GEMINI_SERVER_ERROR") {
      return new Response(JSON.stringify({ error: "AI service temporarily unavailable" }), {
        status: 503,
        headers: { "Content-Type": "application/json" }
      });
    }
    if (message === "GEMINI_TIMEOUT") {
      return new Response(JSON.stringify({ error: "AI service timed out, please try again" }), {
        status: 504,
        headers: { "Content-Type": "application/json" }
      });
    }
    if (message.startsWith("Gemini API error") || message.startsWith("Invalid Gemini") || message.startsWith("Empty Gemini") || message.startsWith("Failed to parse") || message.startsWith("Gemini response validation") || message.startsWith("Gemini API network error")) {
      return new Response(JSON.stringify({ error: "AI service returned invalid response" }), {
        status: 502,
        headers: { "Content-Type": "application/json" }
      });
    }
    
    return new Response(JSON.stringify({ error: "Internal server error" }), {
      status: 500,
      headers: { "Content-Type": "application/json" }
    });
  }
}

// Export for testing
export { validateRequest, validateResponseStructure, buildDefaultResponse, callGeminiAPI, VALID_INTENTS, VALID_LAYERS, VALID_TYPES, VALID_INTENSITIES, VALID_DIRECTIONS, FORBIDDEN_FIELDS, CRITERIA_TEMPLATES, PAYMENT_TEMPLATES, PROMPT_TEMPLATE, GEMINI_RESPONSE_SCHEMA };