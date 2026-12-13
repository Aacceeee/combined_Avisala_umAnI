import {
  createLoginLockoutHandler,
  normalizeTrustedClientIp,
} from "./index.ts";

const config = new Map([
  ["SUPABASE_URL", "https://example.supabase.co"],
  ["SUPABASE_ANON_KEY", "public-test-key"],
  ["SUPABASE_SERVICE_ROLE_KEY", "service-test-key"],
  ["LOGIN_LOCKOUT_HMAC_SECRET", "test-secret-value-that-is-at-least-32-bytes"],
]);

const environment = { get: (name: string) => config.get(name) };

Deno.test("client lockout fingerprint uses the normalized forwarded client IP", async () => {
  const rpcBodies: Record<string, unknown>[] = [];
  const handler = createLoginLockoutHandler({
    env: environment,
    fetcher: async (_input, init) => {
      rpcBodies.push(JSON.parse(String(init?.body)) as Record<string, unknown>);
      return new Response(null, { status: 204 });
    },
  });
  const callFailure = (forwardedFor: string) =>
    handler(
      new Request("https://edge.example/login-lockout", {
        method: "POST",
        headers: { "x-forwarded-for": forwardedFor },
        body: JSON.stringify({
          action: "failure",
          email: "  Person@Example.com ",
        }),
      }),
    );

  const first = await callFailure("203.0.113.8, 198.51.100.1");
  const sameClientDifferentProxy = await callFailure(
    "203.0.113.8, 198.51.100.2",
  );
  const differentClient = await callFailure("203.0.113.9, 198.51.100.1");

  assertEquals(first.status, 200);
  assertEquals(sameClientDifferentProxy.status, 200);
  assertEquals(differentClient.status, 200);
  assertEquals(await first.json(), { status: "recorded" });
  assertEquals(await sameClientDifferentProxy.json(), { status: "recorded" });
  assertEquals(await differentClient.json(), { status: "recorded" });
  assertEquals(rpcBodies[0].target_identifier, "person@example.com");
  assertEquals(
    rpcBodies[0].target_client_fingerprint,
    rpcBodies[1].target_client_fingerprint,
  );
  assertNotEquals(
    rpcBodies[0].target_client_fingerprint,
    rpcBodies[2].target_client_fingerprint,
  );
  assertEquals(
    normalizeTrustedClientIp("203.0.113.8, 198.51.100.1"),
    "203.0.113.8",
  );
});

Deno.test("lockout failure response does not disclose account or lock state", async () => {
  const handler = createLoginLockoutHandler({
    env: environment,
    fetcher: async () => new Response(null, { status: 204 }),
  });
  const response = await handler(
    new Request("https://edge.example/login-lockout", {
      method: "POST",
      headers: { "x-forwarded-for": "203.0.113.8" },
      body: JSON.stringify({
        action: "failure",
        email: "unknown@example.com",
      }),
    }),
  );

  assertEquals(response.status, 200);
  assertEquals(await response.json(), { status: "recorded" });
});

Deno.test("locked login checks return a generic lockout status", async () => {
  const calls: { url: string; init?: RequestInit }[] = [];
  const handler = createLoginLockoutHandler({
    env: environment,
    fetcher: async (input, init) => {
      const url = String(input);
      calls.push({ url, init });
      return Response.json(url.endsWith("/is_account_login_locked"));
    },
  });
  const response = await handler(
    new Request("https://edge.example/login-lockout", {
      method: "POST",
      headers: { "x-forwarded-for": "203.0.113.8" },
      body: JSON.stringify({
        action: "check",
        email: "  person@example.com ",
      }),
    }),
  );

  assertEquals(response.status, 200);
  assertEquals(await response.json(), { status: "locked" });
  assertEquals(
    calls[0].url,
    "https://example.supabase.co/rest/v1/rpc/is_account_login_locked",
  );
  const checkBody = JSON.parse(String(calls[0].init?.body)) as Record<
    string,
    unknown
  >;
  assertEquals(checkBody.target_identifier, "person@example.com");
  assertEquals(
    typeof checkBody.target_client_fingerprint === "string" &&
      /^[0-9a-f]{64}$/.test(checkBody.target_client_fingerprint),
    true,
  );
});

Deno.test("unlocked login checks allow authentication to continue", async () => {
  const handler = createLoginLockoutHandler({
    env: environment,
    fetcher: async () => Response.json(false),
  });
  const response = await handler(
    new Request("https://edge.example/login-lockout", {
      method: "POST",
      headers: { "x-forwarded-for": "203.0.113.8" },
      body: JSON.stringify({
        action: "check",
        email: "person@example.com",
      }),
    }),
  );

  assertEquals(response.status, 200);
  assertEquals(await response.json(), { status: "ready" });
});

Deno.test("failure recording fails closed without a trusted forwarded IP", async () => {
  let rpcCalls = 0;
  const handler = createLoginLockoutHandler({
    env: environment,
    fetcher: async () => {
      rpcCalls += 1;
      return new Response(null, { status: 204 });
    },
  });
  const response = await handler(
    new Request("https://edge.example/login-lockout", {
      method: "POST",
      body: JSON.stringify({
        action: "failure",
        email: "person@example.com",
      }),
    }),
  );

  assertEquals(response.status, 503);
  assertEquals(rpcCalls, 0);
});

Deno.test("clear requires a validated session and clears only its user scope", async () => {
  const calls: { url: string; init?: RequestInit }[] = [];
  const handler = createLoginLockoutHandler({
    env: environment,
    fetcher: async (input, init) => {
      const url = String(input);
      calls.push({ url, init });
      if (url.endsWith("/auth/v1/user")) {
        return Response.json({
          id: "authenticated-user",
          email: "user@example.com",
        });
      }
      if (url.endsWith("/validate_login_lockout_clear")) {
        return Response.json(true);
      }
      return Response.json(false);
    },
  });

  const unauthorized = await handler(
    new Request("https://edge.example/login-lockout", {
      method: "POST",
      headers: { "x-forwarded-for": "203.0.113.8" },
      body: JSON.stringify({ action: "clear" }),
    }),
  );
  assertEquals(unauthorized.status, 401);
  assertEquals(calls.length, 0);

  const rejected = await handler(
    new Request("https://edge.example/login-lockout", {
      method: "POST",
      headers: {
        "authorization": "Bearer user-session-token",
        "x-forwarded-for": "203.0.113.8",
      },
      body: JSON.stringify({
        action: "clear",
        user_id: "attacker-selected-user",
      }),
    }),
  );

  assertEquals(rejected.status, 200);
  assertEquals(await rejected.json(), {
    status: "failed",
    message: "The email or password is incorrect.",
  });
  assertEquals(calls.length, 3);
  assertEquals(
    calls[2].url,
    "https://example.supabase.co/rest/v1/rpc/clear_login_lockout",
  );
  const clearBody = JSON.parse(String(calls[2].init?.body)) as Record<
    string,
    unknown
  >;
  assertEquals(clearBody.target_user_id, "authenticated-user");
  assertEquals(
    typeof clearBody.target_client_fingerprint === "string" &&
      /^[0-9a-f]{64}$/.test(clearBody.target_client_fingerprint),
    true,
  );
});

Deno.test("clear rejects a session without recent password authentication", async () => {
  const urls: string[] = [];
  const handler = createLoginLockoutHandler({
    env: environment,
    fetcher: async (input) => {
      const url = String(input);
      urls.push(url);
      return url.endsWith("/auth/v1/user")
        ? Response.json({ id: "authenticated-user", email: "user@example.com" })
        : Response.json(false);
    },
  });
  const response = await handler(
    new Request("https://edge.example/login-lockout", {
      method: "POST",
      headers: {
        "authorization": "Bearer old-session-token",
        "x-forwarded-for": "203.0.113.8",
      },
      body: JSON.stringify({ action: "clear" }),
    }),
  );

  assertEquals(response.status, 401);
  assertEquals(urls.length, 2);
  assertEquals(
    urls[1],
    "https://example.supabase.co/rest/v1/rpc/validate_login_lockout_clear",
  );
});

function assertEquals(actual: unknown, expected: unknown): void {
  if (JSON.stringify(actual) !== JSON.stringify(expected)) {
    throw new Error(
      `Expected ${JSON.stringify(expected)}, received ${JSON.stringify(actual)}`,
    );
  }
}

function assertNotEquals(actual: unknown, expected: unknown): void {
  if (actual === expected) throw new Error("Expected values to differ.");
}
