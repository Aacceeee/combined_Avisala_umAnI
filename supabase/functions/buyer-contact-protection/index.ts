import "@supabase/functions-js/edge-runtime.d.ts";
import { withSupabase } from "@supabase/server";
import {
  decryptFernet,
  encryptFernet,
  loadFernetKeyRing,
} from "../_shared/fernet.ts";

const PHONE_REGEX = /^(?:09\d{9}|\+639\d{9}|639\d{9})$/;
const UUID_REGEX =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;
const PAYMENT_METHODS = new Set([
  "Cash upon weighing",
  "Bank transfer",
  "Cash on delivery",
]);

type RpcError = { code?: string; message?: string } | null;
type RpcResponse = { data: unknown; error: RpcError };
type RpcClient = {
  rpc(
    name: string,
    args?: Record<string, unknown>,
  ): PromiseLike<RpcResponse>;
};

export type ContactContext = {
  supabase: RpcClient;
  supabaseAdmin: RpcClient;
  userClaims?: { id?: string } | null;
};

type RequestPayload = Record<string, unknown> & { action?: unknown };

const isPermissionError = (error: RpcError): boolean =>
  error?.code === "42501" || error?.message?.includes("42501") === true;

const response = (
  body: Record<string, unknown>,
  status = 200,
): Response =>
  Response.json(body, {
    status,
    headers: { "Cache-Control": "no-store", Vary: "Authorization" },
  });

const isRecord = (value: unknown): value is Record<string, unknown> =>
  typeof value === "object" && value !== null && !Array.isArray(value);

async function callRpc(
  client: RpcClient,
  name: string,
  args?: Record<string, unknown>,
): Promise<RpcResponse> {
  try {
    return await client.rpc(name, args);
  } catch {
    return { data: null, error: { message: "RPC request failed." } };
  }
}

async function accountIsActive(client: RpcClient): Promise<boolean | null> {
  const result = await callRpc(client, "current_user_access_status");
  if (result.error || !Array.isArray(result.data)) return null;
  const access = result.data[0];
  return isRecord(access) ? access.is_active === true : false;
}

async function permissionGranted(
  client: RpcClient,
  permissionKey: string,
): Promise<boolean | null> {
  const result = await callRpc(client, "has_permission", {
    target_permission_key: permissionKey,
  });
  if (result.error) return null;
  return result.data === true;
}

async function auditPermissionDenial(
  ctx: ContactContext,
  userId: string,
  permissionKey: string,
  resource: string,
  resourceId: string | null,
): Promise<boolean> {
  const result = await callRpc(ctx.supabaseAdmin, "record_permission_denial", {
    actor_user_id: userId,
    permission_key: permissionKey,
    resource,
    resource_id: resourceId,
  });
  return !result.error;
}

async function requirePermission(
  ctx: ContactContext,
  userId: string,
  permissionKey: string,
  resource: string,
  resourceId: string | null,
): Promise<Response | null> {
  const allowed = await permissionGranted(ctx.supabase, permissionKey);
  if (allowed === null) {
    return response(
      { status: "failed", message: "Unable to verify account permissions." },
      500,
    );
  }
  if (allowed) return null;
  if (
    !(await auditPermissionDenial(
      ctx,
      userId,
      permissionKey,
      resource,
      resourceId,
    ))
  ) {
    return response(
      {
        status: "failed",
        message: "Unable to record the authorization result.",
      },
      500,
    );
  }
  return response(
    { status: "failed", message: "This operation is not permitted." },
    403,
  );
}

async function requireAnyPermission(
  ctx: ContactContext,
  userId: string,
  permissionKeys: string[],
  resource: string,
  resourceId: string,
): Promise<Response | null> {
  for (const permissionKey of permissionKeys) {
    const allowed = await permissionGranted(ctx.supabase, permissionKey);
    if (allowed === null) {
      return response(
        { status: "failed", message: "Unable to verify account permissions." },
        500,
      );
    }
    if (allowed) return null;
  }
  if (
    !(await auditPermissionDenial(
      ctx,
      userId,
      permissionKeys[0],
      resource,
      resourceId,
    ))
  ) {
    return response(
      {
        status: "failed",
        message: "Unable to record the authorization result.",
      },
      500,
    );
  }
  return response(
    { status: "failed", message: "This operation is not permitted." },
    403,
  );
}

function normalizeContactNumber(value: unknown): string | null {
  if (typeof value !== "string") return null;
  const number = value.trim();
  if (!PHONE_REGEX.test(number)) return null;
  if (number.startsWith("+639")) return number;
  if (number.startsWith("639")) return `+${number}`;
  return `+63${number.slice(1)}`;
}

function validOffer(payload: RequestPayload): boolean {
  const price = payload.new_price;
  const quantity = payload.new_max_quantity;
  const requirements = payload.new_requirements;
  return typeof price === "number" &&
    Number.isFinite(price) &&
    price >= 0.01 &&
    price <= 100000 &&
    typeof quantity === "number" &&
    Number.isSafeInteger(quantity) &&
    quantity >= 1 &&
    quantity <= 10000000 &&
    typeof payload.new_payment_method === "string" &&
    PAYMENT_METHODS.has(payload.new_payment_method) &&
    typeof requirements === "string" &&
    requirements.length <= 500;
}

async function decryptContact(
  ctx: ContactContext,
  rpcName: string,
  args?: Record<string, unknown>,
): Promise<Response> {
  const result = await callRpc(ctx.supabase, rpcName, args);
  if (result.error) {
    return response(
      {
        status: "failed",
        message: "The contact number could not be retrieved.",
      },
      isPermissionError(result.error) ? 403 : 500,
    );
  }
  const rows = Array.isArray(result.data) ? result.data : [];
  const row = rows[0];
  if (!isRecord(row)) {
    return response({ status: "success", contact_number: "" });
  }
  const encrypted = row.contact_number_encrypted;
  if (typeof encrypted !== "string" || !encrypted) {
    return response({ status: "success", contact_number: "" });
  }
  try {
    const keyRing = loadFernetKeyRing(Deno.env.toObject());
    const contactNumber = await decryptFernet(encrypted, keyRing);
    return response({ status: "success", contact_number: contactNumber });
  } catch {
    return response(
      {
        status: "failed",
        message: "The contact number could not be decrypted.",
      },
      503,
    );
  }
}

export async function handleRequest(
  req: Request,
  ctx: ContactContext,
): Promise<Response> {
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
  if (!isRecord(payload) || typeof payload.action !== "string") {
    return response(
      { status: "failed", message: "A valid action is required." },
      400,
    );
  }

  const userId = ctx.userClaims?.id;
  if (!userId) {
    return response(
      { status: "failed", message: "A valid user session is required." },
      401,
    );
  }

  const active = await accountIsActive(ctx.supabase);
  if (active === null) {
    return response(
      { status: "failed", message: "Unable to verify account status." },
      500,
    );
  }
  if (!active) {
    return response(
      { status: "failed", message: "This account is inactive." },
      403,
    );
  }

  const action = payload.action;
  if (action === "get_own") {
    const denied = await requirePermission(
      ctx,
      userId,
      "buyer.profile:read_own",
      "buyer_profiles",
      userId,
    );
    if (denied) return denied;
    return await decryptContact(ctx, "get_own_buyer_contact");
  }

  if (action === "update_own" || action === "update_authorized") {
    const isAdminUpdate = action === "update_authorized";
    const buyerProfileId = typeof payload.buyer_profile_id === "string"
      ? payload.buyer_profile_id
      : "";
    if (
      isAdminUpdate &&
      !UUID_REGEX.test(buyerProfileId)
    ) {
      return response(
        { status: "failed", message: "A valid buyer profile ID is required." },
        422,
      );
    }
    const permissionKey = isAdminUpdate
      ? "admin.buyer_records:update"
      : "buyer.profile:update_own";
    const denied = await requirePermission(
      ctx,
      userId,
      permissionKey,
      "buyer_profiles",
      isAdminUpdate ? buyerProfileId : userId,
    );
    if (denied) return denied;

    const contactNumber = normalizeContactNumber(payload.contact_number);
    if (!contactNumber) {
      return response(
        {
          status: "failed",
          message: "Enter a valid Philippine mobile number.",
        },
        422,
      );
    }
    let encrypted: string;
    let keyId: string;
    try {
      const keyRing = loadFernetKeyRing(Deno.env.toObject());
      keyId = keyRing.activeKeyId;
      encrypted = await encryptFernet(contactNumber, keyRing);
    } catch {
      return response(
        {
          status: "failed",
          message: "Secure contact storage is not configured.",
        },
        503,
      );
    }

    const result = isAdminUpdate
      ? await callRpc(ctx.supabase, "update_authorized_buyer_contact", {
        target_buyer_profile_id: buyerProfileId,
        new_contact_number_encrypted: encrypted,
        new_contact_number_key_id: keyId,
      })
      : await callRpc(ctx.supabase, "update_own_buyer_contact", {
        new_contact_number_encrypted: encrypted,
        new_contact_number_key_id: keyId,
      });
    if (result.error || result.data !== true) {
      return response(
        { status: "failed", message: "The contact number could not be saved." },
        isPermissionError(result.error) ? 403 : 500,
      );
    }
    return response({ status: "success" });
  }

  if (action === "get_authorized") {
    const buyerProfileId = payload.buyer_profile_id;
    if (
      typeof buyerProfileId !== "string" || !UUID_REGEX.test(buyerProfileId)
    ) {
      return response(
        { status: "failed", message: "A valid buyer profile ID is required." },
        422,
      );
    }
    const denied = await requireAnyPermission(
      ctx,
      userId,
      [
        "admin.buyer_records:read",
        "marketplace.buyer:read",
        "buyer.profile:read_own",
      ],
      "buyer_profiles",
      buyerProfileId,
    );
    if (denied) return denied;
    return await decryptContact(ctx, "get_authorized_buyer_contact", {
      target_buyer_profile_id: buyerProfileId,
    });
  }

  if (action === "submit_offer") {
    if (!validOffer(payload)) {
      return response(
        { status: "failed", message: "Enter valid offer details." },
        422,
      );
    }
    const contactNumber = normalizeContactNumber(payload.contact_number);
    if (!contactNumber) {
      return response(
        {
          status: "failed",
          message: "Enter a valid Philippine mobile number.",
        },
        422,
      );
    }
    const profilePermission = await requirePermission(
      ctx,
      userId,
      "buyer.profile:update_own",
      "buyer_profiles",
      userId,
    );
    if (profilePermission) return profilePermission;
    const offerPermissions: string[] = [];
    for (const key of ["buyer.offer:create_own", "buyer.offer:update_own"]) {
      const allowed = await permissionGranted(ctx.supabase, key);
      if (allowed === null) {
        return response(
          {
            status: "failed",
            message: "Unable to verify account permissions.",
          },
          500,
        );
      }
      if (allowed) offerPermissions.push(key);
    }
    if (offerPermissions.length === 0) {
      if (
        !(await auditPermissionDenial(
          ctx,
          userId,
          "buyer.offer:create_own",
          "buyer_offers",
          userId,
        ))
      ) {
        return response(
          {
            status: "failed",
            message: "Unable to record the authorization result.",
          },
          500,
        );
      }
      return response(
        { status: "failed", message: "This operation is not permitted." },
        403,
      );
    }
    let encrypted: string;
    let keyId: string;
    try {
      const keyRing = loadFernetKeyRing(Deno.env.toObject());
      keyId = keyRing.activeKeyId;
      encrypted = await encryptFernet(contactNumber, keyRing);
    } catch {
      return response(
        {
          status: "failed",
          message: "Secure contact storage is not configured.",
        },
        503,
      );
    }
    const result = await callRpc(
      ctx.supabase,
      "submit_buyer_offer_with_contact",
      {
        new_price: payload.new_price,
        new_max_quantity: payload.new_max_quantity,
        new_payment_method: payload.new_payment_method,
        new_requirements: payload.new_requirements,
        new_contact_number_encrypted: encrypted,
        new_contact_number_key_id: keyId,
      },
    );
    if (result.error || typeof result.data !== "string" || !result.data) {
      return response(
        {
          status: "failed",
          message: "The offer and contact number could not be saved.",
        },
        isPermissionError(result.error) ? 403 : 500,
      );
    }
    return response({ status: "success", offer_id: result.data });
  }

  return response(
    { status: "failed", message: "Unsupported contact operation." },
    400,
  );
}

export default {
  fetch: withSupabase({ auth: "user" }, handleRequest),
};
