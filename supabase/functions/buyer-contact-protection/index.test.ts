import { assertEquals, assertMatch } from "jsr:@std/assert@1";
import { type ContactContext, handleRequest } from "./index.ts";

const TEST_KEY = "MDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDA=";
const PYTHON_FERNET_TOKEN =
  "fernet:v1:gAAAAABrGnvEbt1IMuLNxMGA7Bl5XmbXbN_l_VrsJ5eenkJlfABVcT73vbGkbk6HezedLJZXowCefl-8tGRE84fa2dIJsSejqw==";
const USER_ID = "e8c1de51-476a-44ef-865e-ecb2a1c2b201";
const BUYER_PROFILE_ID = "f31f70ae-c15f-4e1f-bcc9-7d01a5a9a190";

async function withTestKey<T>(run: () => Promise<T>): Promise<T> {
  const activeKeyId = Deno.env.get("UMANI_FERNET_ACTIVE_KEY_ID");
  const keyV1 = Deno.env.get("UMANI_FERNET_KEY_V1");
  Deno.env.set("UMANI_FERNET_ACTIVE_KEY_ID", "v1");
  Deno.env.set("UMANI_FERNET_KEY_V1", TEST_KEY);
  try {
    return await run();
  } finally {
    if (activeKeyId === undefined) {
      Deno.env.delete("UMANI_FERNET_ACTIVE_KEY_ID");
    } else {
      Deno.env.set("UMANI_FERNET_ACTIVE_KEY_ID", activeKeyId);
    }
    if (keyV1 === undefined) {
      Deno.env.delete("UMANI_FERNET_KEY_V1");
    } else {
      Deno.env.set("UMANI_FERNET_KEY_V1", keyV1);
    }
  }
}

function request(action: Record<string, unknown>): Request {
  return new Request("https://example.test/functions/v1/contact", {
    method: "POST",
    body: JSON.stringify(action),
    headers: { "Content-Type": "application/json" },
  });
}

Deno.test("submits a contact and offer through the atomic RPC", async () => {
  await withTestKey(async () => {
    const calls: Array<[string, Record<string, unknown> | undefined]> = [];
    const rpc = (name: string, args?: Record<string, unknown>) => {
      calls.push([name, args]);
      if (name === "current_user_access_status") {
        return Promise.resolve({
          data: [{ is_active: true }],
          error: null,
        });
      }
      if (name === "has_permission") {
        return Promise.resolve({ data: true, error: null });
      }
      if (name === "submit_buyer_offer_with_contact") {
        return Promise.resolve({ data: "offer-id", error: null });
      }
      return Promise.resolve({ data: null, error: null });
    };
    const ctx: ContactContext = {
      userClaims: { id: USER_ID },
      supabase: { rpc },
      supabaseAdmin: { rpc },
    };

    const result = await handleRequest(
      request({
        action: "submit_offer",
        new_price: 23.75,
        new_max_quantity: 2500,
        new_payment_method: "Bank transfer",
        new_requirements: "Clean and dry palay",
        contact_number: "09171234567",
      }),
      ctx,
    );
    const body = await result.json();
    const offerCall = calls.find(
      ([name]) => name === "submit_buyer_offer_with_contact",
    );

    assertEquals(result.status, 200);
    assertEquals(body, { status: "success", offer_id: "offer-id" });
    assertEquals(offerCall?.[1]?.new_contact_number_key_id, "v1");
    assertMatch(
      String(offerCall?.[1]?.new_contact_number_encrypted),
      /^fernet:v1:/,
    );
    assertEquals(
      JSON.stringify(offerCall?.[1]).includes("09171234567"),
      false,
    );
  });
});

Deno.test("returns a farmer contact only through the authorized RPC", async () => {
  await withTestKey(async () => {
    const calls: string[] = [];
    const rpc = (name: string, args?: Record<string, unknown>) => {
      calls.push(name);
      if (name === "current_user_access_status") {
        return Promise.resolve({
          data: [{ is_active: true }],
          error: null,
        });
      }
      if (name === "has_permission") {
        return Promise.resolve({
          data: args?.target_permission_key === "marketplace.buyer:read",
          error: null,
        });
      }
      if (name === "get_authorized_buyer_contact") {
        return Promise.resolve({
          data: [{
            contact_number_encrypted: PYTHON_FERNET_TOKEN,
            contact_number_key_id: "v1",
            contact_number_encryption_status: "encrypted",
          }],
          error: null,
        });
      }
      return Promise.resolve({ data: null, error: null });
    };
    const ctx: ContactContext = {
      userClaims: { id: USER_ID },
      supabase: { rpc },
      supabaseAdmin: { rpc },
    };

    const result = await handleRequest(
      request({
        action: "get_authorized",
        buyer_profile_id: BUYER_PROFILE_ID,
      }),
      ctx,
    );

    assertEquals(result.status, 200);
    assertEquals(await result.json(), {
      status: "success",
      contact_number: "09171234567",
    });
    assertEquals(calls.includes("get_authorized_buyer_contact"), true);
  });
});

Deno.test("rejects inactive accounts before contact operations", async () => {
  let contactPermissionChecked = false;
  const rpc = (name: string) => {
    if (name === "current_user_access_status") {
      return Promise.resolve({
        data: [{ is_active: false }],
        error: null,
      });
    }
    contactPermissionChecked = true;
    return Promise.resolve({ data: true, error: null });
  };
  const ctx: ContactContext = {
    userClaims: { id: USER_ID },
    supabase: { rpc },
    supabaseAdmin: { rpc },
  };

  const result = await handleRequest(
    request({
      action: "get_authorized",
      buyer_profile_id: BUYER_PROFILE_ID,
    }),
    ctx,
  );

  assertEquals(result.status, 403);
  assertEquals(contactPermissionChecked, false);
});
