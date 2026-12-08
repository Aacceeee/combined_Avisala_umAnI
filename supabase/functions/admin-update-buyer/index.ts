import "@supabase/functions-js/edge-runtime.d.ts";
import { withSupabase } from "@supabase/server";
import {
  checkPermission,
  checkRecentPasswordAuthentication,
  recordAuditEvent,
} from "../_shared/rbac.ts";

const BUSINESS_TYPES = [
  "Palay Trader",
  "Rice Trader",
  "Rice Mill",
  "Cooperative",
  "Other",
];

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

const requiredText = (value: unknown): value is string =>
  typeof value === "string" && value.trim().length > 0;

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
    if (!isRecord(payload)) {
      return response(
        { status: "failed", message: "Request body must be a JSON object." },
        400,
      );
    }

    const userId = ctx.userClaims?.id;
    if (typeof userId !== "string" || userId.length === 0) {
      return response(
        { status: "failed", message: "A valid user session is required." },
        401,
      );
    }

    const recentAuthentication = await checkRecentPasswordAuthentication(ctx);
    if (recentAuthentication.status === "audit_error") {
      return response(
        {
          status: "failed",
          message: "Unable to verify this account's authentication.",
        },
        500,
      );
    }
    if (recentAuthentication.status !== "allowed") {
      return response(
        {
          status: "failed",
          message: "Please verify your identity again to continue.",
        },
        401,
      );
    }

    const buyerProfileId = requiredText(payload.buyer_profile_id)
      ? payload.buyer_profile_id.trim()
      : "";
    const permission = await checkPermission(
      ctx,
      "admin.buyer_records.update",
      "buyer_profiles",
      buyerProfileId || undefined,
    );
    if (permission.status === "unavailable" || permission.status === "audit_error") {
      return response(
        { status: "failed", message: "Unable to verify this account's permissions." },
        500,
      );
    }
    if (permission.status !== "allowed") {
      return response(
        {
          status: "failed",
          message: "This action is only available to administrators.",
        },
        403,
      );
    }

    const businessName = requiredText(payload.business_name)
      ? payload.business_name.trim()
      : "";
    const businessType = requiredText(payload.business_type)
      ? payload.business_type.trim()
      : "";
    const address = requiredText(payload.address) ? payload.address.trim() : "";
    const contactNumber = requiredText(payload.contact_number)
      ? payload.contact_number.trim()
      : "";
    const email = requiredText(payload.email) ? payload.email.trim() : "";

    if (
      !buyerProfileId ||
      !businessName ||
      businessName.length > 150 ||
      !BUSINESS_TYPES.includes(businessType) ||
      !address ||
      address.length > 500 ||
      !contactNumber ||
      contactNumber.length > 32 ||
      !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email) ||
      email.length > 320
    ) {
      return response(
        { status: "failed", message: "Enter valid buyer details." },
        422,
      );
    }

    let buyerResult;
    try {
      buyerResult = await ctx.supabaseAdmin
        .from("buyer_profiles")
        .select("id,user_id")
        .eq("id", buyerProfileId)
        .maybeSingle();
    } catch {
      return response(
        { status: "failed", message: "Unable to load the buyer profile." },
        500,
      );
    }
    if (buyerResult.error) {
      return response(
        { status: "failed", message: "Unable to load the buyer profile." },
        500,
      );
    }
    const buyerProfile = buyerResult.data;
    if (
      !buyerProfile ||
      typeof buyerProfile.id !== "string" ||
      typeof buyerProfile.user_id !== "string"
    ) {
      return response(
        { status: "failed", message: "The buyer profile was not found." },
        404,
      );
    }

    const authUserResult = await ctx.supabaseAdmin.auth.admin.getUserById(
      buyerProfile.user_id,
    );
    if (authUserResult.error || !authUserResult.data.user) {
      return response(
        { status: "failed", message: "Unable to load the buyer account." },
        500,
      );
    }
    const oldEmail = authUserResult.data.user.email ?? "";
    const emailChanged = oldEmail.toLowerCase() !== email.toLowerCase();

    if (emailChanged) {
      const emailUpdate = await ctx.supabaseAdmin.auth.admin.updateUserById(
        buyerProfile.user_id,
        { email, email_confirm: true },
      );
      if (emailUpdate.error) {
        await recordAuditEvent(
          ctx,
          userId,
          "data_change",
          "update_email",
          "auth.users",
          buyerProfile.user_id,
          "failure",
          { operation: "admin_update_buyer" },
        );
        return response(
          { status: "failed", message: "The buyer email could not be updated." },
          409,
        );
      }
    }

    const profileUpdate = await ctx.supabaseAdmin
      .from("buyer_profiles")
      .update({
        business_name: businessName,
        business_type: businessType,
        address,
        contact_number: contactNumber,
      })
      .eq("id", buyerProfileId)
      .select("id")
      .maybeSingle();

    if (profileUpdate.error || !profileUpdate.data) {
      if (emailChanged) {
        const rollback = await ctx.supabaseAdmin.auth.admin.updateUserById(
          buyerProfile.user_id,
          { email: oldEmail, email_confirm: true },
        );
        if (rollback.error) {
          await recordAuditEvent(
            ctx,
            userId,
            "data_change",
            "update_buyer",
            "buyer_profiles",
            buyerProfileId,
            "failure",
            { email_rollback_failed: true },
          );
          return response(
            {
              status: "failed",
              message:
                "Profile update failed and the changed email could not be restored. Contact support.",
            },
            500,
          );
        }
      }
      await recordAuditEvent(
        ctx,
        userId,
        "data_change",
        "update_buyer",
        "buyer_profiles",
        buyerProfileId,
        "failure",
        { operation: "admin_update_buyer" },
      );
      return response(
        { status: "failed", message: "Buyer details could not be updated." },
        500,
      );
    }

    if (
      !(await recordAuditEvent(
        ctx,
        userId,
        "data_change",
        "update_buyer",
        "buyer_profiles",
        buyerProfileId,
        "success",
        {
          updated_fields: [
            "business_name",
            "business_type",
            "address",
            "contact_number",
            ...(emailChanged ? ["account_email"] : []),
          ],
        },
      ))
    ) {
      return response(
        {
          status: "failed",
          message: "Buyer details were updated, but the audit event could not be stored.",
        },
        500,
      );
    }

    return response({
      status: "success",
      message: "Buyer details were updated.",
    });
  }),
};