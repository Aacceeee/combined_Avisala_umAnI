import { assertEquals } from "jsr:@std/assert@1";
import { checkPermission, type RbacContext } from "./rbac.ts";

function context(allowedKeys: Set<string>) {
  const checks: string[] = [];
  const audits: Record<string, unknown>[] = [];
  const rpc = (name: string, args?: Record<string, unknown>) => {
    if (name === "has_permission") {
      const key = String(args?.target_permission_key ?? "");
      checks.push(key);
      return Promise.resolve({
        data: allowedKeys.has(key),
        error: null,
      });
    }
    audits.push(args ?? {});
    return Promise.resolve({ data: null, error: null });
  };
  const ctx: RbacContext = {
    userClaims: { id: "farmer-id" },
    supabase: { rpc },
    supabaseAdmin: { rpc },
  };
  return { ctx, checks, audits };
}

Deno.test("checks legacy dot-form permissions for older databases", async () => {
  const state = context(new Set(["farmer.profile.update_own"]));

  const result = await checkPermission(
    state.ctx,
    "farmer.profile:update_own",
    "farmer_profiles",
    "farmer-id",
  );

  assertEquals(result, { status: "allowed" });
  assertEquals(state.checks, [
    "farmer.profile:update_own",
    "farmer.profile.update_own",
  ]);
  assertEquals(state.audits, []);
});

Deno.test("does not check legacy key when canonical permission is granted", async () => {
  const state = context(new Set(["marketplace.buyer:read"]));

  const result = await checkPermission(
    state.ctx,
    "marketplace.buyer:read",
    "buyer_profiles",
  );

  assertEquals(result, { status: "allowed" });
  assertEquals(state.checks, ["marketplace.buyer:read"]);
  assertEquals(state.audits, []);
});

Deno.test("records denial only after both permission formats are denied", async () => {
  const state = context(new Set());

  const result = await checkPermission(
    state.ctx,
    "farmer.profile:update_own",
    "farmer_profiles",
    "farmer-id",
  );

  assertEquals(result, { status: "denied" });
  assertEquals(state.checks, [
    "farmer.profile:update_own",
    "farmer.profile.update_own",
  ]);
  assertEquals(state.audits.length, 1);
});
