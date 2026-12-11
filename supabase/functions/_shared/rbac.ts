type RpcError = { message?: string } | null;
type RpcResult = { data: unknown; error: RpcError };
type RpcClient = {
  rpc(
    functionName: string,
    args?: Record<string, unknown>,
  ): PromiseLike<RpcResult>;
};

export type RbacContext = {
  supabase: RpcClient;
  supabaseAdmin: RpcClient;
  userClaims?: {
    id?: string;
    email?: string;
    amr?: unknown;
  } | null;
  jwtClaims?: unknown;
};

export type PermissionResult =
  | { status: "allowed" }
  | { status: "denied" }
  | { status: "unavailable" }
  | { status: "audit_error" };

function containsAmrClaim(
  claims: unknown,
): claims is { amr: unknown } {
  return typeof claims === "object" && claims !== null && "amr" in claims;
}

export function hasRecentPasswordAuthentication(
  userClaims: RbacContext["userClaims"],
  nowEpochSeconds = Date.now() / 1000,
): boolean {
  if (!Array.isArray(userClaims?.amr)) {
    return false;
  }
  return userClaims.amr.some((entry) => {
    if (
      typeof entry !== "object" ||
      entry === null ||
      !("method" in entry) ||
      !("timestamp" in entry)
    ) {
      return false;
    }
    const method = entry.method;
    const timestamp = entry.timestamp;
    return typeof method === "string" &&
      method.toLowerCase() === "password" &&
      typeof timestamp === "number" &&
      Number.isFinite(timestamp) &&
      timestamp >= nowEpochSeconds - 300 &&
      timestamp <= nowEpochSeconds + 30;
  });
}

export async function checkRecentPasswordAuthentication(
  ctx: RbacContext,
): Promise<PermissionResult> {
  const actorId = ctx.userClaims?.id;
  if (!actorId) {
    return { status: "denied" };
  }
  const authenticationClaims = containsAmrClaim(ctx.jwtClaims)
    ? ctx.jwtClaims
    : ctx.userClaims;
  if (hasRecentPasswordAuthentication(authenticationClaims)) {
    return { status: "allowed" };
  }
  if (
    !(await recordAuditEvent(
      ctx,
      actorId,
      "authorization",
      "recent_password_authentication_required",
      "auth.users",
      actorId,
      "denied",
      { max_age_seconds: 300 },
    ))
  ) {
    console.error("Could not persist a recent-authentication denial event.");
    return { status: "audit_error" };
  }
  return { status: "denied" };
}

export async function recordAuditEvent(
  ctx: RbacContext,
  actorId: string,
  eventType: string,
  action: string,
  resource: string,
  resourceId: string | null,
  outcome: "success" | "failure" | "denied",
  details: Record<string, unknown> = {},
): Promise<boolean> {
  const result = await ctx.supabaseAdmin.rpc("record_audit_event", {
    actor_user_id: actorId,
    event_type: eventType,
    event_action: action,
    resource,
    resource_id: resourceId,
    outcome,
    details,
  });
  return !result.error;
}

export async function checkPermission(
  ctx: RbacContext,
  permissionKey: string,
  resource: string,
  resourceId?: string,
): Promise<PermissionResult> {
  const actorId = ctx.userClaims?.id;
  if (!actorId) {
    return { status: "denied" };
  }

  const permission = await ctx.supabase.rpc("has_permission", {
    target_permission_key: permissionKey,
  });
  if (permission.error) {
    return { status: "unavailable" };
  }
  if (permission.data === true) {
    return { status: "allowed" };
  }

  const separator = permissionKey.lastIndexOf(":");
  if (separator > 0) {
    const legacyPermissionKey = `${permissionKey.slice(0, separator)}.${
      permissionKey.slice(separator + 1)
    }`;
    const legacyPermission = await ctx.supabase.rpc("has_permission", {
      target_permission_key: legacyPermissionKey,
    });
    if (legacyPermission.error) {
      return { status: "unavailable" };
    }
    if (legacyPermission.data === true) {
      return { status: "allowed" };
    }
  }

  const audit = await ctx.supabaseAdmin.rpc("record_permission_denial", {
    actor_user_id: actorId,
    permission_key: permissionKey,
    resource,
    resource_id: resourceId ?? null,
  });
  if (audit.error) {
    console.error("Could not persist an authorization-denial audit event.");
    return { status: "audit_error" };
  }
  return { status: "denied" };
}
