import "@supabase/functions-js/edge-runtime.d.ts";
import { withSupabase } from "@supabase/server";
import { checkPermission } from "../_shared/rbac.ts";

const response = (
  body: Record<string, unknown>,
  status = 200,
): Response =>
  Response.json(body, {
    status,
    headers: { "Cache-Control": "no-store" },
  });

const isRecord = (value: unknown): value is Record<string, unknown> =>
  typeof value === "object" && value !== null && !Array.isArray(value);

const KNOWN_PERMISSIONS = new Set([
  "admin.buyer_records.read",
  "admin.buyer_records.update",
  "admin.buyer_accounts.activate",
  "admin.buyer_verification.review",
  "admin.buyer_offers.read",
  "admin.buyer_offers.review",
  "admin.users.read",
  "admin.users.create",
  "admin.users.set_active",
  "admin.roles.assign",
  "admin.roles.revoke",
  "admin.user_profiles.read",
  "admin.farmer_records.read",
  "admin.comparisons.read",
  "audit.farmer_records.read",
  "audit.buyer_records.read",
  "audit.buyer_offers.read",
  "audit.comparisons.read",
  "audit.logs.read",
  "buyer.offer.submit_own",
  "buyer.profile.update_own",
  "farmer.profile.update_own",
]);

export default {
  fetch: withSupabase({ auth: "user" }, async (req, ctx) => {
    if (req.method !== "POST") {
      return response(
        { status: "failed", message: "Only POST requests are supported." },
        405,
      );
    }
    let payload: unknown;
    try {
      payload = await req.json();
    } catch {
      return response(
        { status: "failed", message: "Request body must be valid JSON." },
        400,
      );
    }
    if (!isRecord(payload) || typeof payload.permission !== "string") {
      return response(
        { status: "failed", message: "A permission is required." },
        422,
      );
    }
    const permission = payload.permission;
    if (!KNOWN_PERMISSIONS.has(permission)) {
      return response(
        {
          status: "failed",
          message:
            "Unknown permissions cannot be audited through this endpoint.",
        },
        400,
      );
    }
    const result = await checkPermission(
      ctx,
      permission,
      typeof payload.resource === "string"
        ? payload.resource.slice(0, 120)
        : "protected_operation",
      typeof payload.resource_id === "string"
        ? payload.resource_id.slice(0, 120)
        : undefined,
    );
    if (result.status === "unavailable" || result.status === "audit_error") {
      return response(
        {
          status: "failed",
          message:
            "The authorization denial could not be verified and recorded.",
        },
        500,
      );
    }
    if (result.status === "allowed") {
      return response(
        {
          status: "failed",
          message: "The requested permission is currently allowed.",
        },
        409,
      );
    }
    return response({
      status: "success",
      message: "Authorization denial recorded.",
    });
  }),
};
