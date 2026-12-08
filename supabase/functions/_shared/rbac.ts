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
  userClaims?: { id?: string; email?: string } | null;
};

export type PermissionResult =
  | { status: "allowed" }
  | { status: "denied" }
  | { status: "unavailable" }
  | { status: "audit_error" };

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
