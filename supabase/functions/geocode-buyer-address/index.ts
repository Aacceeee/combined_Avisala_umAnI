import "@supabase/functions-js/edge-runtime.d.ts";
import { withSupabase } from "@supabase/server";
import { checkPermission, recordAuditEvent } from "../_shared/rbac.ts";
import { selectUniqueGeocodingMatch } from "../_shared/geocoding.ts";

type GeocodingStatus = "success" | "failed" | "needs_review";
type ProfileUpdateResult = "saved" | "address_changed" | "error";

const ACCEPTED_MATCH_TYPE = "full_match";
// A full match is not a confidence guarantee; no cutoff is configured yet.
const MIN_ACCEPTED_CONFIDENCE: number | null = null;

const response = (
  body: Record<string, unknown>,
  status = 200,
  headers: HeadersInit = {},
): Response => {
  const responseHeaders = new Headers(headers);
  responseHeaders.set("Cache-Control", "no-store");
  return Response.json(body, {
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
    // The target buyer and address always come from the authenticated profile.

    const userId = ctx.userClaims?.id;
    if (typeof userId !== "string" || userId.length === 0) {
      return response(
        { status: "failed", message: "A valid user session is required." },
        401,
      );
    }

    const permission = await checkPermission(
      ctx,
      "buyer.profile.update_own",
      "buyer_profiles",
      userId,
    );
    if (permission.status === "unavailable" || permission.status === "audit_error") {
      return response(
        { status: "failed", message: "Unable to verify this account's permissions." },
        500,
      );
    }
    if (permission.status !== "allowed") {
      return response(
        { status: "failed", message: "This action is only available to buyers." },
        403,
      );
    }

    let buyerResult;
    try {
      buyerResult = await ctx.supabase
        .from("buyer_profiles")
        .select("id,address")
        .eq("user_id", userId)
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
    const originalAddress = buyerProfile.address;

    const updateBuyerProfile = async (
      values: Record<string, unknown>,
    ): Promise<ProfileUpdateResult> => {
      try {
        let query = ctx.supabaseAdmin
          .from("buyer_profiles")
          .update(values)
          .eq("id", buyerProfile.id)
          .eq("user_id", userId);
        query = typeof originalAddress === "string"
          ? query.eq("address", originalAddress)
          : query.is("address", null);

        const { data, error } = await query
          .select("id,address")
          .maybeSingle();
        if (error) {
          await recordAuditEvent(
            ctx,
            userId,
            "data_change",
            "geocode_update",
            "buyer_profiles",
            buyerProfile.id,
            "failure",
            { operation: "geocode_update" },
          );
          return "error";
        }
        if (!data) {
          return "address_changed";
        }
        if (
          data.id !== buyerProfile.id ||
          data.address !== originalAddress
        ) {
          return "address_changed";
        }
        if (
          !(await recordAuditEvent(
            ctx,
            userId,
            "data_change",
            "geocode_update",
            "buyer_profiles",
            buyerProfile.id,
            "success",
            { updated_fields: Object.keys(values) },
          ))
        ) {
          return "error";
        }
        return "saved";
      } catch {
        await recordAuditEvent(
          ctx,
          userId,
          "data_change",
          "geocode_update",
          "buyer_profiles",
          buyerProfile.id,
          "failure",
          { operation: "geocode_update" },
        );
        return "error";
      }
    };

    const addressChanged = (): Response =>
      response(
        {
          status: "address_changed",
          message: "The saved address changed. Please geocode it again.",
        },
        409,
      );

    const updateFailureResponse = (
      result: ProfileUpdateResult,
      failureMessage: string,
    ): Response | null => {
      if (result === "address_changed") {
        return addressChanged();
      }
      if (result === "error") {
        return response(
          { status: "failed", message: failureMessage },
          500,
        );
      }
      return null;
    };

    const saveFailureStatus = async (
      status: Exclude<GeocodingStatus, "success">,
    ): Promise<ProfileUpdateResult> =>
      updateBuyerProfile({
        latitude: null,
        longitude: null,
        geocoding_status: status,
      });

    const failed = async (
      message: string,
      statusCode: number,
    ): Promise<Response> => {
      const updateResult = await saveFailureStatus("failed");
      const updateResponse = updateFailureResponse(
        updateResult,
        "Unable to save the geocoding status.",
      );
      if (updateResponse) {
        return updateResponse;
      }
      return response({ status: "failed", message }, statusCode);
    };

    const needsReview = async (): Promise<Response> => {
      const updateResult = await saveFailureStatus("needs_review");
      const updateResponse = updateFailureResponse(
        updateResult,
        "Unable to save the geocoding status.",
      );
      if (updateResponse) {
        return updateResponse;
      }
      return response({
        status: "needs_review",
        message: "The address match needs manual review.",
      });
    };

    const address =
      typeof originalAddress === "string"
        ? originalAddress.trim()
        : "";
    if (!address) {
      return failed("A saved business address is required.", 422);
    }

    const apiKey = Deno.env.get("GEOAPIFY_API_KEY");
    if (!apiKey) {
      return failed("Geocoding is not configured.", 500);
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
      return failed("The geocoding service could not be reached.", 502);
    }
    if (!geoResponse.ok) {
      return failed("The geocoding service could not process the address.", 502);
    }

    let geoData: unknown;
    try {
      geoData = await geoResponse.json();
    } catch {
      return failed("The geocoding service returned an invalid response.", 502);
    }
    if (!isRecord(geoData) || !Array.isArray(geoData.results)) {
      return failed("The geocoding service returned an invalid response.", 502);
    }
    if (geoData.results.length === 0) {
      return failed("No usable match was found for the saved address.", 422);
    }
    let result: unknown = geoData.results[0];
    if (geoData.results.length > 1) {
      result = selectUniqueGeocodingMatch(geoData.results, {
        acceptedMatchType: ACCEPTED_MATCH_TYPE,
        minimumConfidence: MIN_ACCEPTED_CONFIDENCE,
      });
      if (result === null) {
        return needsReview();
      }
    }

    if (!isRecord(result)) {
      return failed("The geocoding service returned an invalid result.", 502);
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
      return failed("The geocoding result could not be validated.", 422);
    }
    if (
      rank.match_type !== ACCEPTED_MATCH_TYPE ||
      (
        MIN_ACCEPTED_CONFIDENCE !== null &&
        rank.confidence < MIN_ACCEPTED_CONFIDENCE
      )
    ) {
      return needsReview();
    }

    const updateResult = await updateBuyerProfile({
      latitude,
      longitude,
      geocoding_status: "success",
    });
    const updateResponse = updateFailureResponse(
      updateResult,
      "Unable to save the geocoding result.",
    );
    if (updateResponse) {
      return updateResponse;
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
