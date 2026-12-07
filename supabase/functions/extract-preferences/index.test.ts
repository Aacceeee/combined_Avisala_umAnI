import { assertEquals, assert, assertRejects } from "std/testing/asserts.ts";
import { validateRequest, validateResponseStructure, buildDefaultResponse, callGeminiAPI, VALID_INTENTS, VALID_LAYERS, VALID_TYPES, VALID_INTENSITIES, VALID_DIRECTIONS, FORBIDDEN_FIELDS, CRITERIA_TEMPLATES, PAYMENT_TEMPLATES, PROMPT_TEMPLATE, GEMINI_RESPONSE_SCHEMA } from "./index.ts";

function setEnv(key: string, value: string) {
  Deno.env.set(key, value);
}

function clearEnv(key: string) {
  Deno.env.delete(key);
}

Deno.test("validateRequest - valid message", () => {
  const result = validateRequest({ message: "I want the best price" });
  assert(result.valid);
  assertEquals(result.data?.message, "I want the best price");
  assertEquals(result.data?.conversation_id, undefined);
});

Deno.test("validateRequest - valid message with conversation_id", () => {
  const result = validateRequest({ message: "I want the best price", conversation_id: "conv-123" });
  assert(result.valid);
  assertEquals(result.data?.message, "I want the best price");
  assertEquals(result.data?.conversation_id, "conv-123");
});

Deno.test("validateRequest - missing message", () => {
  const result = validateRequest({});
  assert(!result.valid);
  assertEquals(result.error, "Message must be non-empty string");
});

Deno.test("validateRequest - empty message", () => {
  const result = validateRequest({ message: "" });
  assert(!result.valid);
  assertEquals(result.error, "Message must be non-empty string");
});

Deno.test("validateRequest - message too long", () => {
  const longMessage = "x".repeat(2001);
  const result = validateRequest({ message: longMessage });
  assert(!result.valid);
  assert(result.error?.includes("Message too long"));
});

Deno.test("validateRequest - invalid conversation_id type", () => {
  const result = validateRequest({ message: "test", conversation_id: 123 });
  assert(!result.valid);
  assertEquals(result.error, "conversation_id must be string if provided");
});

Deno.test("validateRequest - non-object body", () => {
  const result = validateRequest("not an object");
  assert(!result.valid);
  assertEquals(result.error, "Request must be object");
});

Deno.test("buildDefaultResponse - returns valid structure", () => {
  const mock = buildDefaultResponse("test message");
  assertEquals(mock.recognized_statement, "test message");
  assertEquals(mock.intent, "MENTION");
  assertEquals(mock.layer, "BOTH");
  assertEquals(mock.clarification_needed, false);
  assert(Array.isArray(mock.gaps));
  assert(Array.isArray(mock.ambiguities));
  assert(Array.isArray(mock.extracted.restrictions));
  assert(Array.isArray(mock.extracted.negations));
  assert(Array.isArray(mock.extracted.acceptances));
  assert(typeof mock.assistant_reply === "string");
  assert(mock.assistant_reply.length > 0);
  for (const key of CRITERIA_TEMPLATES) {
    assert(key in mock.extracted.criteria, `Missing criteria key: ${key}`);
  }
  for (const key of PAYMENT_TEMPLATES) {
    assert(key in mock.extracted.payment_methods, `Missing payment key: ${key}`);
  }
});

Deno.test("validateResponseStructure - valid default response passes", () => {
  const mock = buildDefaultResponse("test message");
  const result = validateResponseStructure(mock);
  if (!result.valid) {
    assert(false, `Validation failed: ${result.error}`);
  }
  assert(result.valid, "Validation should pass");
  assert(result.data);
  assertEquals(result.data?.recognized_statement, "test message");
});

Deno.test("validateResponseStructure - missing recognized_statement fails", () => {
  const mock = buildDefaultResponse("test");
  delete (mock as unknown as Record<string, unknown>).recognized_statement;
  const result = validateResponseStructure(mock);
  assert(!result.valid);
  assertEquals(result.error, "Missing recognized_statement");
});

Deno.test("validateResponseStructure - invalid intent fails", () => {
  const mock = buildDefaultResponse("test");
  mock.intent = "INVALID_INTENT" as any;
  const result = validateResponseStructure(mock);
  assert(!result.valid);
  assert(result.error?.includes("Invalid intent"));
});

Deno.test("validateResponseStructure - invalid layer fails", () => {
  const mock = buildDefaultResponse("test");
  mock.layer = "INVALID_LAYER" as any;
  const result = validateResponseStructure(mock);
  assert(!result.valid);
  assert(result.error?.includes("Invalid layer"));
});

Deno.test("validateResponseStructure - clarification_needed not boolean fails", () => {
  const mock = buildDefaultResponse("test");
  mock.clarification_needed = "true" as any;
  const result = validateResponseStructure(mock);
  assert(!result.valid);
  assertEquals(result.error, "Missing clarification_needed");
});

Deno.test("validateResponseStructure - missing criteria fails", () => {
  const mock = buildDefaultResponse("test");
  delete (mock.extracted as unknown as Record<string, unknown>).criteria;
  const result = validateResponseStructure(mock);
  assert(!result.valid);
  assertEquals(result.error, "Missing criteria");
});

Deno.test("validateResponseStructure - missing payment_methods fails", () => {
  const mock = buildDefaultResponse("test");
  delete (mock.extracted as unknown as Record<string, unknown>).payment_methods;
  const result = validateResponseStructure(mock);
  assert(!result.valid);
  assertEquals(result.error, "Missing payment_methods");
});

Deno.test("validateResponseStructure - invalid criteria type fails", () => {
  const mock = buildDefaultResponse("test");
  mock.extracted.criteria.offered_price = { type: "INVALID", intensity: "UNSPECIFIED", related_to: null, direction: null } as any;
  const result = validateResponseStructure(mock);
  assert(!result.valid);
  assert(result.error?.includes("Invalid type for offered_price"));
});

Deno.test("validateResponseStructure - invalid criteria intensity fails", () => {
  const mock = buildDefaultResponse("test");
  mock.extracted.criteria.offered_price = { type: "EXPLICIT", intensity: "INVALID", related_to: null, direction: null } as any;
  const result = validateResponseStructure(mock);
  assert(!result.valid);
  assert(result.error?.includes("Invalid intensity for offered_price"));
});

Deno.test("validateResponseStructure - invalid related_to fails", () => {
  const mock = buildDefaultResponse("test");
  mock.extracted.criteria.offered_price = { type: "EXPLICIT", intensity: "UNSPECIFIED", related_to: "invalid_key", direction: null } as any;
  const result = validateResponseStructure(mock);
  assert(!result.valid);
  assert(result.error?.includes("Invalid related_to for offered_price"));
});

Deno.test("validateResponseStructure - invalid direction fails", () => {
  const mock = buildDefaultResponse("test");
  mock.extracted.criteria.offered_price = { type: "EXPLICIT", intensity: "UNSPECIFIED", related_to: null, direction: "INVALID" } as any;
  const result = validateResponseStructure(mock);
  assert(!result.valid);
  assert(result.error?.includes("Invalid direction for offered_price"));
});

Deno.test("validateResponseStructure - invalid payment method type fails", () => {
  const mock = buildDefaultResponse("test");
  mock.extracted.payment_methods.cash_upon_weighing = { type: "INVALID", intensity: "UNSPECIFIED", related_to: null, direction: null } as any;
  const result = validateResponseStructure(mock);
  assert(!result.valid);
  assert(result.error?.includes("Invalid type for cash_upon_weighing"));
});

Deno.test("validateResponseStructure - DISTANCE_CAP with invalid value_km fails", () => {
  const mock = buildDefaultResponse("test");
  mock.extracted.restrictions = [{ type: "DISTANCE_CAP", value_km: 0, raw: "test" }];
  const result = validateResponseStructure(mock);
  assert(!result.valid);
  assertEquals(result.error, "DISTANCE_CAP requires value_km > 0");
});

Deno.test("validateResponseStructure - DISTANCE_CAP with negative value_km fails", () => {
  const mock = buildDefaultResponse("test");
  mock.extracted.restrictions = [{ type: "DISTANCE_CAP", value_km: -5, raw: "test" }];
  const result = validateResponseStructure(mock);
  assert(!result.valid);
  assertEquals(result.error, "DISTANCE_CAP requires value_km > 0");
});

Deno.test("validateResponseStructure - PAYMENT_EXCLUSION with invalid method fails", () => {
  const mock = buildDefaultResponse("test");
  mock.extracted.restrictions = [{ type: "PAYMENT_EXCLUSION", method: "invalid" as any, raw: "test" }];
  const result = validateResponseStructure(mock);
  assert(!result.valid);
  assert(result.error?.includes("Invalid payment exclusion method"));
});

Deno.test("validateResponseStructure - restriction missing raw fails", () => {
  const mock = buildDefaultResponse("test");
  mock.extracted.restrictions = [{ type: "DISTANCE_CAP", value_km: 10 } as any];
  const result = validateResponseStructure(mock);
  assert(!result.valid);
  assertEquals(result.error, "Restriction missing raw");
});

Deno.test("validateResponseStructure - negation with invalid method fails", () => {
  const mock = buildDefaultResponse("test");
  mock.extracted.negations = [{ method: "invalid" as any, raw: "test" }];
  const result = validateResponseStructure(mock);
  assert(!result.valid);
  assert(result.error?.includes("Invalid negation method"));
});

Deno.test("validateResponseStructure - negation missing raw fails", () => {
  const mock = buildDefaultResponse("test");
  mock.extracted.negations = [{ method: "cash_upon_weighing" } as any];
  const result = validateResponseStructure(mock);
  assert(!result.valid);
  assertEquals(result.error, "Negation missing raw");
});

Deno.test("validateResponseStructure - acceptance with invalid method fails", () => {
  const mock = buildDefaultResponse("test");
  mock.extracted.acceptances = [{ method: "invalid" as any, raw: "test" }];
  const result = validateResponseStructure(mock);
  assert(!result.valid);
  assert(result.error?.includes("Invalid acceptance method"));
});

Deno.test("validateResponseStructure - invalid gap type fails", () => {
  const mock = buildDefaultResponse("test");
  mock.gaps = [{ type: "INVALID" as any, description: "test" }];
  const result = validateResponseStructure(mock);
  assert(!result.valid);
  assert(result.error?.includes("Invalid gap type"));
});

Deno.test("validateResponseStructure - gap missing description fails", () => {
  const mock = buildDefaultResponse("test");
  mock.gaps = [{ type: "MISSING_PAIRWISE" } as any];
  const result = validateResponseStructure(mock);
  assert(!result.valid);
  assertEquals(result.error, "Gap missing description");
});

Deno.test("validateResponseStructure - invalid ambiguity structure fails", () => {
  const mock = buildDefaultResponse("test");
  mock.ambiguities = [{ text: "test" } as any];
  const result = validateResponseStructure(mock);
  assert(!result.valid);
  assertEquals(result.error, "Invalid ambiguity structure");
});

Deno.test("validateResponseStructure - clarification_needed=true requires suggested_question", () => {
  const mock = buildDefaultResponse("test");
  mock.clarification_needed = true;
  mock.suggested_question = "";
  const result = validateResponseStructure(mock);
  assert(!result.valid);
  assertEquals(result.error, "clarification_needed=true requires suggested_question");
});

Deno.test("validateResponseStructure - missing assistant_reply fails", () => {
  const mock = buildDefaultResponse("test");
  delete (mock as unknown as Record<string, unknown>).assistant_reply;
  const result = validateResponseStructure(mock);
  assert(!result.valid);
  assertEquals(result.error, "Missing or empty assistant_reply");
});

Deno.test("validateResponseStructure - empty assistant_reply fails", () => {
  const mock = buildDefaultResponse("test");
  mock.assistant_reply = "";
  const result = validateResponseStructure(mock);
  assert(!result.valid);
  assertEquals(result.error, "Missing or empty assistant_reply");
});

Deno.test("validateResponseStructure - whitespace-only assistant_reply fails", () => {
  const mock = buildDefaultResponse("test");
  mock.assistant_reply = "   ";
  const result = validateResponseStructure(mock);
  assert(!result.valid);
  assertEquals(result.error, "Missing or empty assistant_reply");
});

Deno.test("validateResponseStructure - forbidden fields rejected", () => {
  for (const field of FORBIDDEN_FIELDS) {
    const mock = buildDefaultResponse("test");
    (mock as unknown as Record<string, unknown>)[field] = "test";
    const result = validateResponseStructure(mock);
    assert(!result.valid, `Field ${field} should be forbidden`);
    assert(result.error?.includes(`Forbidden field in AI response: ${field}`));
  }
});

Deno.test("VALID_INTENTS contains all expected values", () => {
  const expected = [
    "EXPLICIT_PREFERENCE", "RELATIVE_PREFERENCE", "EQUALITY",
    "ACCEPTANCE", "RESTRICTION", "NEGATION", "MENTION",
    "AMBIGUOUS", "CORRECTION"
  ];
  for (const e of expected) {
    assert(VALID_INTENTS.includes(e as typeof VALID_INTENTS[number]), `Missing intent: ${e}`);
  }
  assertEquals(VALID_INTENTS.length, 9);
});

Deno.test("VALID_LAYERS contains expected values", () => {
  assertEquals(VALID_LAYERS, ["CRITERIA", "PAYMENT_METHODS", "BOTH"]);
});

Deno.test("VALID_TYPES contains expected values", () => {
  assertEquals(VALID_TYPES, ["EXPLICIT", "RELATIVE", "EQUALITY", "MENTION", "NONE"]);
});

Deno.test("VALID_INTENSITIES contains expected values", () => {
  assertEquals(VALID_INTENSITIES, ["SLIGHT", "MODERATE", "STRONG", "VERY_STRONG", "UNSPECIFIED"]);
});

Deno.test("VALID_DIRECTIONS contains expected values", () => {
  assertEquals(VALID_DIRECTIONS, ["GREATER", "LESS", "EQUAL"]);
});

// ===== GEMINI API INTEGRATION TESTS (mocked) =====

Deno.test("callGeminiAPI - throws when API key not configured", async () => {
  clearEnv("GEMINI_API_KEY");
  await assertRejects(
    async () => { await callGeminiAPI("test message"); },
    Error,
    "GEMINI_API_KEY not configured"
  );
});

Deno.test("callGeminiAPI - successful extraction with explicit criteria and assistant_reply", async () => {
  setEnv("GEMINI_API_KEY", "test-api-key");
  
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async (input: string | URL | Request, init?: RequestInit) => {
    const mockResponse = {
      candidates: [{
        content: {
          parts: [{
            text: JSON.stringify({
              recognized_statement: "I want the best price",
              intent: "EXPLICIT_PREFERENCE",
              layer: "CRITERIA",
              clarification_needed: false,
              suggested_question: null,
              assistant_reply: "Got it, you're looking for the highest price offer. Let me find buyers who can match that.",
              gaps: [],
              ambiguities: [],
              extracted: {
                criteria: {
                  offered_price: { type: "EXPLICIT", intensity: "STRONG", related_to: null, direction: "GREATER" },
                  payment_reliability: null,
                  buyer_reputation: null,
                  distance_to_buyer: null,
                  organic_certification: null,
                  crop_quality: null,
                  harvest_timing: null,
                  contract_flexibility: null,
                  market_access: null,
                  input_supply: null,
                  technical_support: null,
                  post_harvest_services: null
                },
                payment_methods: {
                  cash_upon_weighing: null,
                  bank_transfer_24h: null,
                  bank_transfer_48h: null,
                  bank_transfer_7d: null,
                  mobile_money: null,
                  partial_advance: null,
                  installment_30d: null,
                  installment_60d: null,
                  barter_trade: null,
                  check_payment: null
                },
                restrictions: [],
                negations: [],
                acceptances: []
              }
            })
          }]
        }
      }]
    };
    return new Response(JSON.stringify(mockResponse), {
      status: 200,
      headers: { "Content-Type": "application/json" }
    });
  };

  try {
    const result = await callGeminiAPI("I want the best price");
    assertEquals(result.recognized_statement, "I want the best price");
    assertEquals(result.intent, "EXPLICIT_PREFERENCE");
    assertEquals(result.layer, "CRITERIA");
    assertEquals(result.extracted.criteria.offered_price?.type, "EXPLICIT");
    assertEquals(result.extracted.criteria.offered_price?.intensity, "STRONG");
    assertEquals(result.extracted.criteria.offered_price?.direction, "GREATER");
    assertEquals(result.assistant_reply, "Got it, you're looking for the highest price offer. Let me find buyers who can match that.");
    assert(!result.assistant_reply.toLowerCase().includes("template"));
    assert(!result.assistant_reply.toLowerCase().includes("weight"));
    assert(!result.assistant_reply.toLowerCase().includes("saaty"));
  } finally {
    globalThis.fetch = originalFetch;
    clearEnv("GEMINI_API_KEY");
  }
});

Deno.test("callGeminiAPI - successful extraction with payment method and Filipino reply", async () => {
  setEnv("GEMINI_API_KEY", "test-api-key");
  
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async (input: string | URL | Request, init?: RequestInit) => {
    const mockResponse = {
      candidates: [{
        content: {
          parts: [{
            text: JSON.stringify({
              recognized_statement: "Gusto ko cash on delivery",
              intent: "ACCEPTANCE",
              layer: "PAYMENT_METHODS",
              clarification_needed: false,
              suggested_question: null,
              assistant_reply: "Sige, cash on delivery. Tandaan ko yan para sa inyo.",
              gaps: [],
              ambiguities: [],
              extracted: {
                criteria: Object.fromEntries(CRITERIA_TEMPLATES.map(k => [k, null])),
                payment_methods: {
                  cash_upon_weighing: { type: "EXPLICIT", intensity: "MODERATE", related_to: null, direction: null },
                  bank_transfer_24h: null,
                  bank_transfer_48h: null,
                  bank_transfer_7d: null,
                  mobile_money: null,
                  partial_advance: null,
                  installment_30d: null,
                  installment_60d: null,
                  barter_trade: null,
                  check_payment: null
                },
                restrictions: [],
                negations: [],
                acceptances: [{ method: "cash_upon_weighing", raw: "cash on delivery" }]
              }
            })
          }]
        }
      }]
    };
    return new Response(JSON.stringify(mockResponse), {
      status: 200,
      headers: { "Content-Type": "application/json" }
    });
  };

  try {
    const result = await callGeminiAPI("Gusto ko cash on delivery");
    assertEquals(result.intent, "ACCEPTANCE");
    assertEquals(result.layer, "PAYMENT_METHODS");
    assertEquals(result.extracted.payment_methods.cash_upon_weighing?.type, "EXPLICIT");
    assertEquals(result.extracted.acceptances.length, 1);
    assertEquals(result.extracted.acceptances[0].method, "cash_upon_weighing");
    assertEquals(result.assistant_reply, "Sige, cash on delivery. Tandaan ko yan para sa inyo.");
    assert(!result.assistant_reply.toLowerCase().includes("template"));
  } finally {
    globalThis.fetch = originalFetch;
    clearEnv("GEMINI_API_KEY");
  }
});

Deno.test("callGeminiAPI - handles missing preferences with contextual reply", async () => {
  setEnv("GEMINI_API_KEY", "test-api-key");
  
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async (input: string | URL | Request, init?: RequestInit) => {
    const mockResponse = {
      candidates: [{
        content: {
          parts: [{
            text: JSON.stringify({
              recognized_statement: "Hello",
              intent: "MENTION",
              layer: "BOTH",
              clarification_needed: false,
              suggested_question: null,
              assistant_reply: "Kumusta! Ano pong gusto niyong ibenta o ano ang kailangan ninyong tulong?",
              gaps: [{ type: "MISSING_CRITERIA", description: "No criteria mentioned" }],
              ambiguities: [],
              extracted: {
                criteria: Object.fromEntries(CRITERIA_TEMPLATES.map(k => [k, null])),
                payment_methods: Object.fromEntries(PAYMENT_TEMPLATES.map(k => [k, null])),
                restrictions: [],
                negations: [],
                acceptances: []
              }
            })
          }]
        }
      }]
    };
    return new Response(JSON.stringify(mockResponse), {
      status: 200,
      headers: { "Content-Type": "application/json" }
    });
  };

  try {
    const result = await callGeminiAPI("Hello");
    assertEquals(result.intent, "MENTION");
    for (const val of Object.values(result.extracted.criteria)) {
      assertEquals(val, null);
    }
    for (const val of Object.values(result.extracted.payment_methods)) {
      assertEquals(val, null);
    }
    assert(result.assistant_reply.includes("Ano") || result.assistant_reply.includes("gusto"));
  } finally {
    globalThis.fetch = originalFetch;
    clearEnv("GEMINI_API_KEY");
  }
});

Deno.test("callGeminiAPI - handles ambiguity with clarification_needed and contextual question", async () => {
  setEnv("GEMINI_API_KEY", "test-api-key");
  
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async (input: string | URL | Request, init?: RequestInit) => {
    const mockResponse = {
      candidates: [{
        content: {
          parts: [{
            text: JSON.stringify({
              recognized_statement: "I want good terms",
              intent: "AMBIGUOUS",
              layer: "BOTH",
              clarification_needed: true,
              suggested_question: "What specific terms are important to you - price, payment timing, or something else?",
              assistant_reply: "I understand you want good terms. Could you clarify what matters most - higher price, faster payment, or flexible contract?",
              gaps: [],
              ambiguities: [{ text: "good terms", possible_interpretations: ["high price", "reliable payment", "flexible contract", "quick payment"] }],
              extracted: {
                criteria: Object.fromEntries(CRITERIA_TEMPLATES.map(k => [k, null])),
                payment_methods: Object.fromEntries(PAYMENT_TEMPLATES.map(k => [k, null])),
                restrictions: [],
                negations: [],
                acceptances: []
              }
            })
          }]
        }
      }]
    };
    return new Response(JSON.stringify(mockResponse), {
      status: 200,
      headers: { "Content-Type": "application/json" }
    });
  };

  try {
    const result = await callGeminiAPI("I want good terms");
    assertEquals(result.intent, "AMBIGUOUS");
    assertEquals(result.clarification_needed, true);
    assert(result.suggested_question?.includes("specific terms"));
    assertEquals(result.ambiguities.length, 1);
    assert(result.ambiguities[0].possible_interpretations.length > 0);
    assert(result.assistant_reply.includes("clarify") || result.assistant_reply.includes("specific"));
  } finally {
    globalThis.fetch = originalFetch;
    clearEnv("GEMINI_API_KEY");
  }
});

Deno.test("callGeminiAPI - handles negations and restrictions with natural reply", async () => {
  setEnv("GEMINI_API_KEY", "test-api-key");
  
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async (input: string | URL | Request, init?: RequestInit) => {
    const mockResponse = {
      candidates: [{
        content: {
          parts: [{
            text: JSON.stringify({
              recognized_statement: "No bank transfers, only within 20km",
              intent: "RESTRICTION",
              layer: "BOTH",
              clarification_needed: false,
              suggested_question: null,
              assistant_reply: "Noted - no bank transfers and within 20km distance. I'll filter buyers accordingly.",
              gaps: [],
              ambiguities: [],
              extracted: {
                criteria: Object.fromEntries(CRITERIA_TEMPLATES.map(k => [k, null])),
                payment_methods: Object.fromEntries(PAYMENT_TEMPLATES.map(k => [k, null])),
                restrictions: [
                  { type: "DISTANCE_CAP", value_km: 20, raw: "within 20km" },
                  { type: "PAYMENT_EXCLUSION", method: "bank_transfer_24h", raw: "No bank transfers" }
                ],
                negations: [{ method: "bank_transfer_24h", raw: "No bank transfers" }],
                acceptances: []
              }
            })
          }]
        }
      }]
    };
    return new Response(JSON.stringify(mockResponse), {
      status: 200,
      headers: { "Content-Type": "application/json" }
    });
  };

  try {
    const result = await callGeminiAPI("No bank transfers, only within 20km");
    assertEquals(result.intent, "RESTRICTION");
    assertEquals(result.extracted.restrictions.length, 2);
    assertEquals(result.extracted.restrictions[0].type, "DISTANCE_CAP");
    assertEquals(result.extracted.restrictions[0].value_km, 20);
    assertEquals(result.extracted.restrictions[1].type, "PAYMENT_EXCLUSION");
    assertEquals(result.extracted.restrictions[1].method, "bank_transfer_24h");
    assertEquals(result.extracted.negations.length, 1);
    assertEquals(result.extracted.negations[0].method, "bank_transfer_24h");
    assert(result.assistant_reply.includes("20km") || result.assistant_reply.toLowerCase().includes("bank transfer"));
  } finally {
    globalThis.fetch = originalFetch;
    clearEnv("GEMINI_API_KEY");
  }
});

Deno.test("callGeminiAPI - handles invalid JSON response from Gemini", async () => {
  setEnv("GEMINI_API_KEY", "test-api-key");
  
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async (input: string | URL | Request, init?: RequestInit) => {
    const mockResponse = {
      candidates: [{
        content: {
          parts: [{
            text: "not valid json"
          }]
        }
      }]
    };
    return new Response(JSON.stringify(mockResponse), {
      status: 200,
      headers: { "Content-Type": "application/json" }
    });
  };

  try {
    await assertRejects(
      async () => { await callGeminiAPI("test"); },
      Error,
      "Failed to parse Gemini JSON response"
    );
  } finally {
    globalThis.fetch = originalFetch;
    clearEnv("GEMINI_API_KEY");
  }
});

Deno.test("callGeminiAPI - handles forbidden fields in response", async () => {
  setEnv("GEMINI_API_KEY", "test-api-key");
  
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async (input: string | URL | Request, init?: RequestInit) => {
    const mockResponse = {
      candidates: [{
        content: {
          parts: [{
            text: JSON.stringify({
              recognized_statement: "test",
              intent: "MENTION",
              layer: "BOTH",
              clarification_needed: false,
              suggested_question: null,
              assistant_reply: "test reply",
              gaps: [],
              ambiguities: [],
              extracted: {
                criteria: Object.fromEntries(CRITERIA_TEMPLATES.map(k => [k, null])),
                payment_methods: Object.fromEntries(PAYMENT_TEMPLATES.map(k => [k, null])),
                restrictions: [],
                negations: [],
                acceptances: []
              },
              weights: [0.5, 0.5]
            })
          }]
        }
      }]
    };
    return new Response(JSON.stringify(mockResponse), {
      status: 200,
      headers: { "Content-Type": "application/json" }
    });
  };

  try {
    await assertRejects(
      async () => { await callGeminiAPI("test"); },
      Error,
      "Gemini response validation failed"
    );
  } finally {
    globalThis.fetch = originalFetch;
    clearEnv("GEMINI_API_KEY");
  }
});

Deno.test("callGeminiAPI - handles missing API key error", async () => {
  clearEnv("GEMINI_API_KEY");
  
  await assertRejects(
    async () => { await callGeminiAPI("test"); },
    Error,
    "GEMINI_API_KEY not configured"
  );
});

Deno.test("callGeminiAPI - handles rate limit (429)", async () => {
  setEnv("GEMINI_API_KEY", "test-api-key");
  
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async (input: string | URL | Request, init?: RequestInit) => {
    return new Response("Rate limited", { status: 429 });
  };

  try {
    await assertRejects(
      async () => { await callGeminiAPI("test"); },
      Error,
      "GEMINI_RATE_LIMIT"
    );
  } finally {
    globalThis.fetch = originalFetch;
    clearEnv("GEMINI_API_KEY");
  }
});

Deno.test("callGeminiAPI - handles server error (500)", async () => {
  setEnv("GEMINI_API_KEY", "test-api-key");
  
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async (input: string | URL | Request, init?: RequestInit) => {
    return new Response("Internal Server Error", { status: 500 });
  };

  try {
    await assertRejects(
      async () => { await callGeminiAPI("test"); },
      Error,
      "GEMINI_SERVER_ERROR"
    );
  } finally {
    globalThis.fetch = originalFetch;
    clearEnv("GEMINI_API_KEY");
  }
});

Deno.test("callGeminiAPI - handles timeout/network error", async () => {
  setEnv("GEMINI_API_KEY", "test-api-key");
  
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async (input: string | URL | Request, init?: RequestInit) => {
    throw new Error("Network error");
  };

  try {
    await assertRejects(
      async () => { await callGeminiAPI("test"); },
      Error,
      "Network error"
    );
  } finally {
    globalThis.fetch = originalFetch;
    clearEnv("GEMINI_API_KEY");
  }
});

Deno.test("callGeminiAPI - handles empty response from Gemini", async () => {
  setEnv("GEMINI_API_KEY", "test-api-key");
  
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async (input: string | URL | Request, init?: RequestInit) => {
    const mockResponse = {
      candidates: [{
        content: {
          parts: [{}]
        }
      }]
    };
    return new Response(JSON.stringify(mockResponse), {
      status: 200,
      headers: { "Content-Type": "application/json" }
    });
  };

  try {
    await assertRejects(
      async () => { await callGeminiAPI("test"); },
      Error,
      "Empty Gemini response"
    );
  } finally {
    globalThis.fetch = originalFetch;
    clearEnv("GEMINI_API_KEY");
  }
});

Deno.test("callGeminiAPI - handles invalid response structure from Gemini", async () => {
  setEnv("GEMINI_API_KEY", "test-api-key");
  
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async (input: string | URL | Request, init?: RequestInit) => {
    const mockResponse = { invalid: "structure" };
    return new Response(JSON.stringify(mockResponse), {
      status: 200,
      headers: { "Content-Type": "application/json" }
    });
  };

  try {
    await assertRejects(
      async () => { await callGeminiAPI("test"); },
      Error,
      "Invalid Gemini response structure"
    );
  } finally {
    globalThis.fetch = originalFetch;
    clearEnv("GEMINI_API_KEY");
  }
});

Deno.test("CRITERIA_TEMPLATES has 12 entries", () => {
  assertEquals(CRITERIA_TEMPLATES.length, 12);
});

Deno.test("PAYMENT_TEMPLATES has 10 entries", () => {
  assertEquals(PAYMENT_TEMPLATES.length, 10);
});

Deno.test("PROMPT_TEMPLATE contains all valid enums", () => {
  for (const intent of VALID_INTENTS) {
    assert(PROMPT_TEMPLATE.includes(intent), `Missing intent in prompt: ${intent}`);
  }
  for (const layer of VALID_LAYERS) {
    assert(PROMPT_TEMPLATE.includes(layer), `Missing layer in prompt: ${layer}`);
  }
  for (const type of VALID_TYPES) {
    assert(PROMPT_TEMPLATE.includes(type), `Missing type in prompt: ${type}`);
  }
  for (const intensity of VALID_INTENSITIES) {
    assert(PROMPT_TEMPLATE.includes(intensity), `Missing intensity in prompt: ${intensity}`);
  }
  for (const direction of VALID_DIRECTIONS) {
    assert(PROMPT_TEMPLATE.includes(direction), `Missing direction in prompt: ${direction}`);
  }
  for (const field of FORBIDDEN_FIELDS) {
    assert(PROMPT_TEMPLATE.includes(field), `Missing forbidden field in prompt: ${field}`);
  }
});

Deno.test("GEMINI_RESPONSE_SCHEMA includes assistant_reply", () => {
  const schema = GEMINI_RESPONSE_SCHEMA as unknown as { properties: Record<string, unknown> };
  assert("assistant_reply" in schema.properties);
  const assistantReplySchema = schema.properties.assistant_reply as { type: string };
  assertEquals(assistantReplySchema.type, "string");
});

Deno.test("GEMINI_RESPONSE_SCHEMA includes all required fields", () => {
  const schema = GEMINI_RESPONSE_SCHEMA as unknown as { required: readonly string[] };
  const required = schema.required;
  const expectedRequired = [
    "recognized_statement", "intent", "layer", "clarification_needed",
    "suggested_question", "assistant_reply", "gaps", "ambiguities", "extracted"
  ];
  for (const field of expectedRequired) {
    assert(required.includes(field), `Missing required field in schema: ${field}`);
  }
});

Deno.test("GEMINI_RESPONSE_SCHEMA validates assistant_reply as string", () => {
  const schema = GEMINI_RESPONSE_SCHEMA as unknown as { properties: Record<string, unknown> };
  const replySchema = schema.properties.assistant_reply as { type: string };
  assertEquals(replySchema.type, "string");
});

Deno.test("GEMINI_RESPONSE_SCHEMA - assistant_reply not in forbidden fields", () => {
  const schema = GEMINI_RESPONSE_SCHEMA as unknown as { properties: Record<string, unknown> };
  for (const field of FORBIDDEN_FIELDS) {
    assert(!(field in schema.properties), `Forbidden field ${field} should not be in response schema`);
  }
});