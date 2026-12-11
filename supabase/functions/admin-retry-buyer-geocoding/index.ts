import "@supabase/functions-js/edge-runtime.d.ts";
import { withSupabase } from "@supabase/server";
import {
  checkPermission,
  checkRecentPasswordAuthentication,
  recordAuditEvent,
} from "../_shared/rbac.ts";
import { selectUniqueGeocodingMatch } from "../_shared/geocoding.ts";

type GeocodingStatus = "success" | "failed" | "needs_review";
type ProfileUpdateResult = "saved" | "address_changed" | "error";

const ACCEPTED_MATCH_TYPE = "full_match";
const MIN_ACCEPTED_CONFIDENCE = 0.9;

const response = (
  body: Record<string, unknown>,
  status = 200,
  headers: HeadersInit = {},
): Response => {
  const responseHeaders = new Headers(headers);
  responseHeaders.set("Cache-Control", "no-store");
  const responseBody = status >= 400 && typeof body.message === "string"
    ? { ...body, error: body.message }
    : body;
  return Response.json(responseBody, {
    status,
    headers: responseHeaders,
  });
};

const isRecord = (value: unknown): value is Record<string, unknown> =>
  typeof value === "object" && value !== null && !Array.isArray(value);

export default {
  fetch: withSupabase({ auth: "user" }, async (req, ctx) => {
    if (req.method !== "POST") {
      return response(
        { status: "failed", message: "Only POST requests are supported." },
        405,
        { Allow: "POST" },
      );
    }

    let body: string;
    try {
      body = await req.text();
    } catch {
      return response(
        { status: "failed", message: "Unable to read the request body." },
        400,
      );
    }
    if (body.trim()) {
      let payload: unknown;
      try {
        payload = JSON.parse(body);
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

    const permission = await checkPermission(
      ctx,
      "admin.buyer_records.update",
      "buyer_profiles",
    );
    if (permission.status === "unavailable" || permission.status === "audit_error") {
      return response(
        { status: "failed", message: "Unable to verify this account's permissions." },
        500,
      );
    }
    if (permission.status !== "allowed") {
      return response(
        { status: "failed", message: "This action is only available to administrators." },
        403,
      );
    }

    const saveGeocoding = async (
      buyerProfileId: string,
      values: Record<string, string | number | null>,
    ): Promise<boolean> => {
      const update = await ctx.supabaseAdmin
        .from("buyer_profiles")
        .update(values)
        .eq("id", buyerProfileId);
      if (update.error) {
        await recordAuditEvent(
          ctx,
          userId,
          "data_change",
          "update_geocoding",
          "buyer_profiles",
          buyerProfileId,
          "failure",
          { operation: "admin_retry_buyer_geocoding" },
        );
        return false;
      }
      return recordAuditEvent(
        ctx,
        userId,
        "data_change",
        "update_geocoding",
        "buyer_profiles",
        buyerProfileId,
        "success",
        { updated_fields: Object.keys(values) },
      );
    };

    // Parse request body for target buyer_profile_id
    let targetBuyerProfileId: string | undefined;
    if (body.trim()) {
      const payload = JSON.parse(body);
      if (isRecord(payload) && typeof payload.buyer_profile_id === "string") {
        targetBuyerProfileId = payload.buyer_profile_id.trim();
      }
    }
    if (!targetBuyerProfileId) {
      return response(
        { status: "failed", message: "A valid buyer_profile_id is required." },
        422,
      );
    }

    // Load the target buyer profile using service-role (admin access)
    let buyerResult;
    try {
      buyerResult = await ctx.supabaseAdmin
        .from("buyer_profiles")
        .select("id, address, user_id")
        .eq("id", targetBuyerProfileId)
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
    if (!buyerProfile || typeof buyerProfile.id !== "string") {
      return response(
        { status: "failed", message: "The buyer profile was not found." },
        404,
      );
    }

    const targetUserId = buyerProfile.user_id;
    const originalAddress = buyerProfile.address;

    const address =
      typeof originalAddress === "string"
        ? originalAddress.trim()
        : "";
    if (!address) {
      return response(
        { status: "failed", message: "The buyer profile has no saved address." },
        422,
      );
    }

    const apiKey = Deno.env.get("GEOAPIFY_API_KEY");
    if (!apiKey) {
      return response(
        { status: "failed", message: "Geocoding is not configured." },
        500,
      );
    }

    const geocodingUrl = new URL(
      "https://api.geoapify.com/v1/geocode/search",
    );
    geocodingUrl.searchParams.set("text", address);
    geocodingUrl.searchParams.set("filter", "countrycode:ph");
    geocodingUrl.searchParams.set("format", "json");
    geocodingUrl.searchParams.set("limit", "5");
    geocodingUrl.searchParams.set("apiKey", apiKey);

    let geoResponse: Response;
    try {
      geoResponse = await fetch(geocodingUrl, {
        signal: AbortSignal.timeout(10_000),
      });
    } catch {
      return response(
        { status: "failed", message: "The geocoding service could not be reached." },
        502,
      );
    }
    if (!geoResponse.ok) {
      return response(
        { status: "failed", message: "The geocoding service could not process the address." },
        502,
      );
    }

    let geoData: unknown;
    try {
      geoData = await geoResponse.json();
    } catch {
      return response(
        { status: "failed", message: "The geocoding service returned an invalid response." },
        502,
      );
    }
    if (!isRecord(geoData) || !Array.isArray(geoData.results)) {
      return response(
        { status: "failed", message: "The geocoding service returned an invalid response." },
        502,
      );
    }
    if (geoData.results.length === 0) {
      const saved = await saveGeocoding(targetBuyerProfileId, {
          latitude: null,
          longitude: null,
          geocoding_status: "failed",
        });
      if (!saved) {
        return response(
          { status: "failed", message: "The geocoding status could not be saved." },
          500,
        );
      }
      return response(
        { status: "failed", message: "No usable match was found for the saved address." },
        422,
      );
    }
    let result: unknown = geoData.results[0];
    if (geoData.results.length > 1) {
      result = selectUniqueGeocodingMatch(geoData.results, {
        acceptedMatchType: ACCEPTED_MATCH_TYPE,
        minimumConfidence: MIN_ACCEPTED_CONFIDENCE,
      });
      if (result === null) {
        const saved = await saveGeocoding(targetBuyerProfileId, {
          latitude: null,
          longitude: null,
          geocoding_status: "needs_review",
        });
        if (!saved) {
          return response(
            { status: "failed", message: "The geocoding status could not be saved." },
            500,
          );
        }
        return response(
          {
            status: "needs_review",
            message: "No single high-confidence full match was found; the address needs manual review.",
          },
          200,
        );
      }
    }

    if (!isRecord(result)) {
      return response(
        { status: "failed", message: "The geocoding service returned an invalid result." },
        502,
      );
    }

    const latitude = result.lat;
    const longitude = result.lon;
    const rank = result.rank;
    if (
      result.country_code !== "ph" ||
      typeof latitude !== "number" ||
      !Number.isFinite(latitude) ||
      latitude < -90 ||
      latitude > 90 ||
      typeof longitude !== "number" ||
      !Number.isFinite(longitude) ||
      longitude < -180 ||
      longitude > 180 ||
      !isRecord(rank) ||
      typeof rank.confidence !== "number" ||
      !Number.isFinite(rank.confidence) ||
      rank.confidence < 0 ||
      rank.confidence > 1 ||
      typeof rank.match_type !== "string" ||
      rank.match_type.length === 0
    ) {
      const saved = await saveGeocoding(targetBuyerProfileId, {
          latitude: null,
          longitude: null,
          geocoding_status: "failed",
        });
      if (!saved) {
        return response(
          { status: "failed", message: "The geocoding status could not be saved." },
          500,
        );
      }
      return response(
        { status: "failed", message: "The geocoding result could not be validated." },
        422,
      );
    }
    if (
      rank.match_type !== ACCEPTED_MATCH_TYPE ||
      rank.confidence < MIN_ACCEPTED_CONFIDENCE
    ) {
      const saved = await saveGeocoding(targetBuyerProfileId, {
          latitude: null,
          longitude: null,
          geocoding_status: "needs_review",
        });
      if (!saved) {
        return response(
          { status: "failed", message: "The geocoding status could not be saved." },
          500,
        );
      }
      return response(
        { status: "needs_review", message: "The address match needs manual review." },
        200,
      );
    }

    // Save success status with coordinates
    const saved = await saveGeocoding(targetBuyerProfileId, {
        latitude,
        longitude,
        geocoding_status: "success",
      });
    if (!saved) {
      return response(
        { status: "failed", message: "The geocoding result could not be saved." },
        500,
      );
    }

    return response({
      status: "success",
      message: "Business address coordinates were saved.",
      latitude,
      longitude,
      confidence: rank.confidence,
      match_type: rank.match_type,
    });
  }),
};