const TOKEN_PREFIX = "fernet:";
const FERNET_VERSION = 0x80;
const MAX_CLOCK_SKEW_SECONDS = 60;

export type FernetKeyRing = {
  activeKeyId: string;
  keys: ReadonlyMap<string, Uint8Array>;
};

function copyToArrayBuffer(value: Uint8Array): ArrayBuffer {
  const buffer = new ArrayBuffer(value.length);
  new Uint8Array(buffer).set(value);
  return buffer;
}

const encodeBase64Url = (value: Uint8Array): string =>
  btoa(String.fromCharCode(...value))
    .replace(/\+/g, "-")
    .replace(/\//g, "_");

const decodeBase64Url = (value: string): Uint8Array => {
  if (!/^[A-Za-z0-9_-]+={0,2}$/.test(value)) {
    throw new Error("Invalid Fernet token encoding.");
  }
  const unpadded = value.replace(/=+$/g, "");
  const base64 = unpadded.replace(/-/g, "+").replace(/_/g, "/");
  const padded = base64 + "=".repeat((4 - base64.length % 4) % 4);
  const decoded = atob(padded);
  return Uint8Array.from(decoded, (character) => character.charCodeAt(0));
};

const normalizeKeyId = (value: string): string =>
  value.toLowerCase().replace(/_/g, "-");

export function loadFernetKeyRing(
  environment: Record<string, string>,
): FernetKeyRing {
  const activeSetting = environment.UMANI_FERNET_ACTIVE_KEY_ID?.trim();
  if (!activeSetting || !/^[A-Za-z0-9_-]{1,64}$/.test(activeSetting)) {
    throw new Error("The active Fernet key ID is not configured.");
  }

  const activeKeyId = normalizeKeyId(activeSetting);
  const keys = new Map<string, Uint8Array>();
  for (const [name, configuredKey] of Object.entries(environment)) {
    if (!name.startsWith("UMANI_FERNET_KEY_") || !configuredKey.trim()) {
      continue;
    }
    const keyId = normalizeKeyId(
      name.slice("UMANI_FERNET_KEY_".length),
    );
    if (!/^[a-z0-9-]{1,64}$/.test(keyId)) {
      throw new Error("A configured Fernet key ID is invalid.");
    }
    const rawKey = decodeBase64Url(configuredKey.trim());
    if (rawKey.length !== 32 || keys.has(keyId)) {
      throw new Error("A configured Fernet key is invalid.");
    }
    keys.set(keyId, rawKey);
  }
  if (!keys.has(activeKeyId)) {
    throw new Error("The active Fernet key is not configured.");
  }
  return { activeKeyId, keys };
}

async function importHmacKey(rawKey: Uint8Array): Promise<CryptoKey> {
  return await crypto.subtle.importKey(
    "raw",
    copyToArrayBuffer(rawKey),
    { name: "HMAC", hash: "SHA-256" },
    false,
    ["sign", "verify"],
  );
}

async function importAesKey(rawKey: Uint8Array): Promise<CryptoKey> {
  return await crypto.subtle.importKey(
    "raw",
    copyToArrayBuffer(rawKey),
    { name: "AES-CBC" },
    false,
    ["encrypt", "decrypt"],
  );
}

function concatenate(...parts: Uint8Array[]): Uint8Array {
  const result = new Uint8Array(
    parts.reduce((total, part) => total + part.length, 0),
  );
  let offset = 0;
  for (const part of parts) {
    result.set(part, offset);
    offset += part.length;
  }
  return result;
}

export async function encryptFernet(
  plaintext: string,
  keyRing: FernetKeyRing,
  nowMilliseconds = Date.now(),
): Promise<string> {
  const rawKey = keyRing.keys.get(keyRing.activeKeyId);
  if (!rawKey || rawKey.length !== 32) {
    throw new Error("The active Fernet key is unavailable.");
  }

  const timestamp = new Uint8Array(8);
  new DataView(timestamp.buffer).setBigUint64(
    0,
    BigInt(Math.floor(nowMilliseconds / 1000)),
    false,
  );
  const iv = crypto.getRandomValues(new Uint8Array(16));
  const signingKey = rawKey.subarray(0, 16);
  const encryptionKey = rawKey.subarray(16);
  const ciphertext = new Uint8Array(
    await crypto.subtle.encrypt(
      { name: "AES-CBC", iv },
      await importAesKey(encryptionKey),
      copyToArrayBuffer(new TextEncoder().encode(plaintext)),
    ),
  );
  const unsignedToken = concatenate(
    new Uint8Array([FERNET_VERSION]),
    timestamp,
    iv,
    ciphertext,
  );
  const signature = new Uint8Array(
    await crypto.subtle.sign(
      "HMAC",
      await importHmacKey(signingKey),
      copyToArrayBuffer(unsignedToken),
    ),
  );
  return `${TOKEN_PREFIX}${keyRing.activeKeyId}:${
    encodeBase64Url(
      concatenate(unsignedToken, signature),
    )
  }`;
}

export async function decryptFernet(
  encryptedValue: string,
  keyRing: FernetKeyRing,
  nowMilliseconds = Date.now(),
): Promise<string> {
  const match = /^fernet:([^:]+):([A-Za-z0-9_-]+={0,2})$/.exec(encryptedValue);
  if (!match) {
    throw new Error("The encrypted contact format is invalid.");
  }
  const keyId = normalizeKeyId(match[1]);
  const rawKey = keyRing.keys.get(keyId);
  if (!rawKey || rawKey.length !== 32) {
    throw new Error("The Fernet decryption key is unavailable.");
  }

  const token = decodeBase64Url(match[2]);
  const minimumLength = 1 + 8 + 16 + 16 + 32;
  if (token.length < minimumLength || token[0] !== FERNET_VERSION) {
    throw new Error("The Fernet token is invalid.");
  }
  const unsignedToken = token.subarray(0, token.length - 32);
  const signature = token.subarray(token.length - 32);
  const validSignature = await crypto.subtle.verify(
    "HMAC",
    await importHmacKey(rawKey.subarray(0, 16)),
    copyToArrayBuffer(signature),
    copyToArrayBuffer(unsignedToken),
  );
  if (!validSignature) {
    throw new Error("The Fernet token signature is invalid.");
  }

  const timestamp = Number(
    new DataView(token.buffer, token.byteOffset + 1, 8).getBigUint64(0, false),
  );
  if (timestamp > Math.floor(nowMilliseconds / 1000) + MAX_CLOCK_SKEW_SECONDS) {
    throw new Error("The Fernet token timestamp is invalid.");
  }
  const ciphertext = token.subarray(25, token.length - 32);
  if (ciphertext.length === 0 || ciphertext.length % 16 !== 0) {
    throw new Error("The Fernet ciphertext is invalid.");
  }

  const plaintext = await crypto.subtle.decrypt(
    {
      name: "AES-CBC",
      iv: copyToArrayBuffer(token.subarray(9, 25)),
    },
    await importAesKey(rawKey.subarray(16)),
    copyToArrayBuffer(ciphertext),
  );
  return new TextDecoder("utf-8", { fatal: true }).decode(plaintext);
}
