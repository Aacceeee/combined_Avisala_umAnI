import "@supabase/functions-js/edge-runtime.d.ts";
import { withSupabase } from "@supabase/server";
import {
  checkPermission,
  checkRecentPasswordAuthentication,
  recordAuditEvent,
} from "../_shared/rbac.ts";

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

const text = (value: unknown): string =>
  typeof value === "string" ? value.trim() : "";

const ROLES = new Set(["farmer", "buyer", "admin", "auditor"]);
const BUSINESS_TYPES = new Set([
  "Palay Trader",
  "Rice Trader",
  "Rice Mill",
  "Cooperative",
  "Other",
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
    if (!isRecord(payload)) {
      return response(
        { status: "failed", message: "Request body must be a JSON object." },
        400,
      );
    }

    const actorId = ctx.userClaims?.id;
    if (!actorId) {
      return response(
        { status: "failed", message: "A valid user session is required." },
        401,
      );
    }

    const action = text(payload.action);
    const permissionByAction: Record<string, string> = {
      list: "admin.users.read",
      create: "admin.users.create",
      set_active: "admin.users.set_active",
      assign_role: "admin.roles.assign",
      revoke_role: "admin.roles.revoke",
    };
    const permission = permissionByAction[action];
    if (!permission) {
      return response(
        { status: "failed", message: "Unsupported user-management action." },
        400,
      );
    }

    if (action !== "list") {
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
    }

    const targetUserId = text(payload.user_id);
    const permissionResult = await checkPermission(
      ctx,
      permission,
      action === "list" || action === "create" ? "profiles" : "user_roles",
      targetUserId || undefined,
    );
    if (
      permissionResult.status === "unavailable" ||
      permissionResult.status === "audit_error"
    ) {
      return response(
        {
          status: "failed",
          message: "Unable to verify this account's permissions.",
        },
        500,
      );
    }
    if (permissionResult.status !== "allowed") {
      return response(
        { status: "failed", message: "This action is not permitted." },
        403,
      );
    }

    if (action === "list") {
      const result = await ctx.supabase.rpc("admin_list_user_access");
      if (result.error) {
        return response(
          {
            status: "failed",
            message: "User access records could not be loaded.",
          },
          500,
        );
      }
      return response({ status: "success", users: result.data });
    }

    if (action === "create") {
      const email = text(payload.email);
      const username = text(payload.username);
      const fullName = text(payload.full_name);
      const role = text(payload.role).toLowerCase();
      const businessName = text(payload.business_name);
      const businessType = text(payload.business_type);
      const address = text(payload.address);
      const contactNumber = text(payload.contact_number);
      const phoneNumber = text(payload.phone_number);
      const location = text(payload.location);
      if (
        !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email) ||
        email.length > 320 ||
        !username ||
        username.length > 80 ||
        !fullName ||
        fullName.length > 150 ||
        !ROLES.has(role) ||
        (role === "buyer" &&
          (!businessName ||
            businessName.length > 150 ||
            !BUSINESS_TYPES.has(businessType) ||
            !address ||
            address.length > 500 ||
            !contactNumber ||
            contactNumber.length > 32))
      ) {
        return response(
          { status: "failed", message: "Enter valid account details." },
          422,
        );
      }

      const signupRole = role === "admin" || role === "auditor"
        ? "farmer"
        : role;
      const metadata: Record<string, string> = {
        role: signupRole,
        username,
        full_name: fullName,
      };
      if (signupRole === "farmer") {
        if (phoneNumber) metadata.phone_number = phoneNumber.slice(0, 32);
        if (location) metadata.location = location.slice(0, 120);
      } else {
        metadata.business_name = businessName;
        metadata.business_type = businessType;
        metadata.address = address;
        metadata.contact_number = contactNumber;
      }

      const invited = await ctx.supabaseAdmin.auth.admin.inviteUserByEmail(
        email,
        { data: metadata },
      );
      const invitedUserId = invited.data.user?.id;
      if (invited.error || !invitedUserId) {
        return response(
          {
            status: "failed",
            message: "The account invitation could not be created.",
          },
          409,
        );
      }

      const assigned = await ctx.supabase.rpc("admin_set_initial_user_role", {
        target_user_id: invitedUserId,
        target_role_key: role,
      });
      if (assigned.error) {
        const deletion = await ctx.supabaseAdmin.auth.admin.deleteUser(
          invitedUserId,
        );
        return response(
          {
            status: "failed",
            message: deletion.error
              ? "Account setup failed and the pending invitation could not be removed. Contact support."
              : "The invited account could not be assigned its role.",
          },
          500,
        );
      }
      if (
        !(await recordAuditEvent(
          ctx,
          actorId,
          "user_management",
          "create_user",
          "auth.users",
          invitedUserId,
          "success",
          { role },
        ))
      ) {
        const deletion = await ctx.supabaseAdmin.auth.admin.deleteUser(
          invitedUserId,
        );
        return response(
          {
            status: "failed",
            message: deletion.error
              ? "Account setup succeeded, but its audit event could not be stored and the account could not be removed. Contact support."
              : "The account invitation was rolled back because its audit event could not be stored.",
          },
          500,
        );
      }
      return response({
        status: "success",
        message: "The account invitation was sent.",
        user_id: invitedUserId,
      });
    }

    if (!targetUserId) {
      return response(
        { status: "failed", message: "A user ID is required." },
        422,
      );
    }

    let result;
    let auditAction = action;
    if (action === "set_active") {
      if (typeof payload.is_active !== "boolean") {
        return response(
          { status: "failed", message: "A valid account status is required." },
          422,
        );
      }
      result = await ctx.supabase.rpc("admin_set_user_active", {
        target_user_id: targetUserId,
        new_is_active: payload.is_active,
      });
    } else {
      const role = text(payload.role).toLowerCase();
      if (!ROLES.has(role)) {
        return response(
          { status: "failed", message: "A valid role is required." },
          422,
        );
      }
      auditAction = `${action}:${role}`;
      result = await ctx.supabase.rpc(
        action === "assign_role"
          ? "admin_assign_user_role"
          : "admin_revoke_user_role",
        {
          target_user_id: targetUserId,
          target_role_key: role,
        },
      );
    }

    if (result.error) {
      if (
        !(await recordAuditEvent(
          ctx,
          actorId,
          "user_management",
          auditAction,
          "user_roles",
          targetUserId,
          "denied",
          { reason: "operation_rejected" },
        ))
      ) {
        return response(
          {
            status: "failed",
            message:
              "The operation failed and its audit event could not be stored.",
          },
          500,
        );
      }
      return response(
        {
          status: "failed",
          message: "The requested user-management change was rejected.",
        },
        409,
      );
    }
    return response({
      status: "success",
      message: "The user access record was updated.",
    });
  }),
};
