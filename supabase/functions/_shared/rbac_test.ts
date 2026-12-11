import {
  checkRecentPasswordAuthentication,
  hasRecentPasswordAuthentication,
  type RbacContext,
} from "./rbac.ts";

function assertEqual<T>(actual: T, expected: T): void {
  if (actual !== expected) {
    throw new Error(`Expected ${String(expected)}, received ${String(actual)}.`);
  }
}

const now = 1_800_000_000;

Deno.test("recent password authentication accepts a fresh signed AMR entry", () => {
  assertEqual(
    hasRecentPasswordAuthentication(
      { id: "actor", amr: [{ method: "password", timestamp: now - 60 }] },
      now,
    ),
    true,
  );
});

Deno.test("recent password authentication rejects stale, future, or non-password AMR", () => {
  assertEqual(
    hasRecentPasswordAuthentication(
      { id: "actor", amr: [{ method: "password", timestamp: now - 301 }] },
      now,
    ),
    false,
  );
  assertEqual(
    hasRecentPasswordAuthentication(
      { id: "actor", amr: [{ method: "password", timestamp: now + 31 }] },
      now,
    ),
    false,
  );
  assertEqual(
    hasRecentPasswordAuthentication(
      { id: "actor", amr: [{ method: "email", timestamp: now }] },
      now,
    ),
    false,
  );
  assertEqual(hasRecentPasswordAuthentication({ id: "actor" }, now), false);
});

Deno.test("recent-auth check allows fresh credentials without recording a denial", async () => {
  let auditCalls = 0;
  const ctx: RbacContext = {
    userClaims: {
      id: "actor",
      amr: [{ method: "password", timestamp: Date.now() / 1000 }],
    },
    supabase: { rpc: async () => ({ data: true, error: null }) },
    supabaseAdmin: {
      rpc: async () => {
        auditCalls += 1;
        return { data: null, error: null };
      },
    },
  };

  const result = await checkRecentPasswordAuthentication(ctx);

  assertEqual(result.status, "allowed");
  assertEqual(auditCalls, 0);
});

Deno.test("recent-auth check reads AMR from full JWT claims", async () => {
  let auditCalls = 0;
  const ctx: RbacContext = {
    userClaims: {
      id: "actor",
      email: "admin@example.com",
    },
    jwtClaims: {
      amr: [{ method: "password", timestamp: Date.now() / 1000 }],
    },
    supabase: { rpc: async () => ({ data: true, error: null }) },
    supabaseAdmin: {
      rpc: async () => {
        auditCalls += 1;
        return { data: null, error: null };
      },
    },
  };

  const result = await checkRecentPasswordAuthentication(ctx);

  assertEqual(result.status, "allowed");
  assertEqual(auditCalls, 0);
});

Deno.test("recent-auth check denies stale credentials and records the denial", async () => {
  const auditCalls: Array<[string, Record<string, unknown> | undefined]> = [];
  const ctx: RbacContext = {
    userClaims: {
      id: "actor",
      amr: [{ method: "password", timestamp: Date.now() / 1000 - 301 }],
    },
    supabase: { rpc: async () => ({ data: true, error: null }) },
    supabaseAdmin: {
      rpc: async (name, args) => {
        auditCalls.push([name, args]);
        return { data: null, error: null };
      },
    },
  };

  const result = await checkRecentPasswordAuthentication(ctx);

  assertEqual(result.status, "denied");
  assertEqual(auditCalls.length, 1);
  assertEqual(auditCalls[0][0], "record_audit_event");
  assertEqual(auditCalls[0][1]?.actor_user_id, "actor");
  assertEqual(auditCalls[0][1]?.outcome, "denied");
});
