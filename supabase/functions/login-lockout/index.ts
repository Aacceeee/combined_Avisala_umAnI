const JSON_HEADERS = {
  "Cache-Control": "no-store",
  "Content-Type": "application/json",
  "Vary": "Authorization",
};
const INVALID_CREDENTIALS_MESSAGE = "The email or password is incorrect.";

const CORS_HEADERS = {
  "Access-Control-Allow-Headers": "authorization, apikey, content-type, x-client-info",
  "Access-Control-Allow-Methods": "POST, OPTIONS",
  "Access-Control-Allow-Origin": "*",
};

type Environment = {
  get(name: string): string | undefined;
};

type LoginLockoutDependencies = {
  env: Environment;
  fetcher: typeof fetch;
};

type JsonRecord = Record<string, unknown>;

const isRecord = (value: unknown): value is JsonRecord =>
  typeof value === "object" && value !== null && !Array.isArray(value);

const response = (
  body: JsonRecord,
  status = 200,
): Response =>
  Response.json(body, {
    status,
    headers: { ...JSON_HEADERS, ...CORS_HEADERS },
  });

const normalizeEmail = (email: string): string =>
  email.trim().toLowerCase();

export function normalizeTrustedClientIp(header: string | null): string | null {
  if (!header) return null;

  // Supabase's Edge Function example uses the first forwarded address as the client IP.
  const forwardedIp = header.split(",")[0]?.trim().toLowerCase();
  if (!forwardedIp) return null;

  const unwrapped = forwardedIp.startsWith("[") && forwardedIp.endsWith("]")
    ? forwardedIp.slice(1, -1)
    : forwardedIp;

  if (/^\d{1,3}(?:\.\d{1,3}){3}$/.test(unwrapped)) {
    const octets = unwrapped.split(".").map(Number);
    if (octets.some((octet) => octet < 0 || octet > 255)) return null;
    return octets.join(".");
  }

  if (
    !unwrapped.includes(":") ||
    !/^[0-9a-f:.]+$/i.test(unwrapped)
  ) return null;
  try {
    const normalized = new URL(`http://[${unwrapped}]/`).hostname;
    return normalized.slice(1, -1).toLowerCase();
  } catch {
    return null;
  }
}

async function clientFingerprint(
  email: string,
  ip: string,
  secret: string,
): Promise<string> {
  const encoder = new TextEncoder();
  const key = await crypto.subtle.importKey(
    "raw",
    encoder.encode(secret),
    { name: "HMAC", hash: "SHA-256" },
    false,
    ["sign"],
  );
  const signature = await crypto.subtle.sign(
    "HMAC",
    key,
    encoder.encode(`${email}\0${ip}`),
  );
  return Array.from(new Uint8Array(signature), (byte) =>
    byte.toString(16).padStart(2, "0")
  ).join("");
}

async function serviceRpc(
  fetcher: typeof fetch,
  supabaseUrl: string,
  serviceRoleKey: string,
  functionName: string,
  body: JsonRecord,
): Promise<Response> {
  return await fetcher(
    `${supabaseUrl.replace(/\/+$/, "")}/rest/v1/rpc/${functionName}`,
    {
      method: "POST",
      headers: {
        "apikey": serviceRoleKey,
        "Authorization": `Bearer ${serviceRoleKey}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify(body),
    },
  );
}

async function authenticatedUser(
  fetcher: typeof fetch,
  supabaseUrl: string,
  anonKey: string,
  token: string,
): Promise<{ id: string; email: string } | null> {
  try {
    const result = await fetcher(
      `${supabaseUrl.replace(/\/+$/, "")}/auth/v1/user`,
      {
        headers: {
          "apikey": anonKey,
          "Authorization": `Bearer ${token}`,
        },
      },
    );
    if (!result.ok) return null;
    const user: unknown = await result.json();
    if (
      !isRecord(user) || typeof user.id !== "string" ||
      typeof user.email !== "string"
    ) return null;
    return { id: user.id, email: normalizeEmail(user.email) };
  } catch {
    return null;
  }
}

async function hasRecentPasswordAuthentication(
  fetcher: typeof fetch,
  supabaseUrl: string,
  anonKey: string,
  token: string,
): Promise<boolean> {
  try {
    const result = await fetcher(
      `${supabaseUrl.replace(/\/+$/, "")}/rest/v1/rpc/validate_login_lockout_clear`,
      {
        method: "POST",
        headers: {
          "apikey": anonKey,
          "Authorization": `Bearer ${token}`,
          "Content-Type": "application/json",
        },
        body: "{}",
      },
    );
    if (!result.ok) return false;
    return await result.json() === true;
  } catch {
    return false;
  }
}

export function createLoginLockoutHandler(
  dependencies: LoginLockoutDependencies = {
    env: Deno.env,
    fetcher: fetch,
  },
): (request: Request) => Promise<Response> {
  const { env, fetcher } = dependencies;

  return async (request: Request): Promise<Response> => {
    if (request.method === "OPTIONS") {
      return new Response(null, { status: 204, headers: CORS_HEADERS });
    }
    if (request.method !== "POST") {
      return response({ status: "failed" }, 405);
    }

    let payload: unknown;
    try {
      payload = await request.json();
    } catch {
      return response({ status: "failed" }, 400);
    }
    if (!isRecord(payload)) return response({ status: "failed" }, 400);

    const supabaseUrl = env.get("SUPABASE_URL")?.trim();
    const anonKey = (
      env.get("SUPABASE_ANON_KEY") ??
      env.get("SUPABASE_PUBLISHABLE_KEY")
    )?.trim();
    const serviceRoleKey = env.get("SUPABASE_SERVICE_ROLE_KEY")?.trim();
    const hmacSecret = env.get("LOGIN_LOCKOUT_HMAC_SECRET") ?? "";
    if (
      !supabaseUrl || !anonKey || !serviceRoleKey ||
      new TextEncoder().encode(hmacSecret).length < 32
    ) {
      return response({ status: "unavailable" }, 503);
    }

    const ip = normalizeTrustedClientIp(
      request.headers.get("x-forwarded-for"),
    );
    if (!ip) return response({ status: "unavailable" }, 503);

    if (payload.action === "check") {
      if (typeof payload.email !== "string" || payload.email.length > 320) {
        return response({ status: "failed" }, 400);
      }

      const email = normalizeEmail(payload.email);
      const fingerprint = await clientFingerprint(email, ip, hmacSecret);
      try {
        const result = await serviceRpc(
          fetcher,
          supabaseUrl,
          serviceRoleKey,
          "is_account_login_locked",
          {
            target_identifier: email,
            target_client_fingerprint: fingerprint,
          },
        );
        if (!result.ok) return response({ status: "unavailable" }, 503);
        const isLocked: unknown = await result.json();
        if (typeof isLocked !== "boolean") {
          return response({ status: "unavailable" }, 503);
        }
        return isLocked
          ? response({ status: "locked" })
          : response({ status: "ready" });
      } catch {
        return response({ status: "unavailable" }, 503);
      }
    }

    if (payload.action === "failure") {
      if (typeof payload.email !== "string" || payload.email.length > 320) {
        return response({ status: "failed" }, 400);
      }

      const email = normalizeEmail(payload.email);
      const fingerprint = await clientFingerprint(email, ip, hmacSecret);
      try {
        const result = await serviceRpc(
          fetcher,
          supabaseUrl,
          serviceRoleKey,
          "record_account_login_failure",
          {
            target_identifier: email,
            target_client_fingerprint: fingerprint,
          },
        );
        if (!result.ok) return response({ status: "unavailable" }, 503);
      } catch {
        return response({ status: "unavailable" }, 503);
      }
      return response({ status: "recorded" });
    }

    if (payload.action !== "clear") {
      return response({ status: "failed" }, 400);
    }

    const authorization = request.headers.get("authorization") ?? "";
    const tokenMatch = authorization.match(/^Bearer\s+(\S+)$/i);
    if (!tokenMatch) return response({ status: "unauthorized" }, 401);

    const user = await authenticatedUser(
      fetcher,
      supabaseUrl,
      anonKey,
      tokenMatch[1],
    );
    if (!user) return response({ status: "unauthorized" }, 401);
    if (
      !await hasRecentPasswordAuthentication(
        fetcher,
        supabaseUrl,
        anonKey,
        tokenMatch[1],
      )
    ) return response({ status: "unauthorized" }, 401);

    const fingerprint = await clientFingerprint(user.email, ip, hmacSecret);
    try {
      const result = await serviceRpc(
        fetcher,
        supabaseUrl,
        serviceRoleKey,
        "clear_login_lockout",
        {
          target_user_id: user.id,
          target_client_fingerprint: fingerprint,
        },
      );
      if (!result.ok) return response({ status: "unavailable" }, 503);
      const wasCleared: unknown = await result.json();
      if (wasCleared !== true) {
        return response({
          status: "failed",
          message: INVALID_CREDENTIALS_MESSAGE,
        });
      }
    } catch {
      return response({ status: "unavailable" }, 503);
    }
    return response({ status: "cleared" });
  };
}

if (import.meta.main) {
  Deno.serve(createLoginLockoutHandler());
}
