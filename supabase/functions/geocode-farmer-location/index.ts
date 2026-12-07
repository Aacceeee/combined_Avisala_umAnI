import "@supabase/functions-js/edge-runtime.d.ts";
import { withSupabase } from "@supabase/server";

type GeocodingStatus = "success" | "failed" | "needs_review";
type ProfileUpdateResult = "saved" | "location_changed" | "error";
type SupabaseQueryResult = { data: unknown; error: unknown };
type DiagnosticFields = Record<string, string | number | boolean>;

const ACCEPTED_MATCH_TYPE = "full_match";
const MIN_ACCEPTED_CONFIDENCE = 0.9;
const MAX_LOCATION_LENGTH = 120;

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

const logStage = (stage: string, fields: DiagnosticFields = {}): void => {
  console.info(JSON.stringify({
    event: "geocode-farmer-location",
    stage,
    ...fields,
  }));
};

const safeErrorDetails = (error: unknown): DiagnosticFields => {
  const errorName =
    error instanceof Error
      ? error.name
      : isRecord(error) && typeof error.name === "string"
      ? error.name
      : "UnknownError";
  const errorType = /^[A-Za-z][A-Za-z0-9_]{0,39}$/.test(errorName)
    ? errorName
    : "Error";
  return { error_type: errorType };
};

const logDiagnosticError = (
  stage: string,
  error: unknown,
  fields: DiagnosticFields = {},
): void => {
  console.error(JSON.stringify({
    event: "geocode-farmer-location",
    stage,
    ...fields,
    ...safeErrorDetails(error),
  }));
};

const safeQueryErrorDetails = (error: unknown): DiagnosticFields => {
  if (!isRecord(error)) {
    return {};
  }

  const code = error.code;
  const status = typeof error.status === "number"
    ? error.status
    : error.statusCode;

  return {
    ...(typeof code === "string" &&
        /^(?:[A-Z0-9]{5}|PGRST[0-9]{3})$/.test(code)
      ? { error_code: code }
      : {}),
    ...(typeof status === "number" &&
        Number.isInteger(status) &&
        status >= 100 &&
        status <= 599
      ? { http_status: status }
      : {}),
  };
};

const isSupabaseQueryResult = (
  value: unknown,
): value is SupabaseQueryResult =>
  isRecord(value) &&
  Object.prototype.hasOwnProperty.call(value, "data") &&
  Object.prototype.hasOwnProperty.call(value, "error");

const isNullableString = (value: unknown): value is string | null =>
  value === null || typeof value === "string";

const supabaseHandler = withSupabase({ auth: "user" }, async (req, ctx) => {
  let currentStage = "request_received";
  const markStage = (
    stage: string,
    fields: DiagnosticFields = {},
  ): void => {
    currentStage = stage;
    logStage(stage, fields);
  };

  try {
    markStage("request_received");
    if (req.method !== "POST") {
      markStage("request_rejected", { reason: "method" });
      return response(
        { status: "error", message: "Only POST requests are supported." },
        405,
        { Allow: "POST" },
      );
    }

    let payload: unknown;
    try {
      payload = await req.json();
    } catch {
      markStage("request_rejected", { reason: "invalid_json" });
      return response(
        { status: "error", message: "Request body must be valid JSON." },
        400,
      );
    }
    if (!isRecord(payload)) {
      markStage("request_rejected", { reason: "body_not_object" });
      return response(
        { status: "error", message: "Request body must be a JSON object." },
        400,
      );
    }

    const submittedLocation = payload.location;
    const expectedLocation = payload.expected_location;
    if (
      Object.keys(payload).some(
        (key) => key !== "location" && key !== "expected_location",
      ) ||
      !Object.prototype.hasOwnProperty.call(payload, "expected_location") ||
      typeof submittedLocation !== "string" ||
      !isNullableString(expectedLocation)
    ) {
      markStage("request_rejected", { reason: "invalid_fields" });
      return response(
        {
          status: "error",
          message: "A location and expected_location value are required.",
        },
        400,
      );
    }

    const location = submittedLocation.trim();
    if (
      location.length < 2 ||
      location.length > MAX_LOCATION_LENGTH
    ) {
      markStage("request_rejected", { reason: "invalid_location_length" });
      return response(
        {
          status: "error",
          message: "Location must be between 2 and 120 characters.",
        },
        400,
      );
    }
    markStage("request_validated");

    const userId = ctx.userClaims?.id;
    if (typeof userId !== "string" || userId.length === 0) {
      markStage("authenticated_user_rejected");
      return response(
        { status: "error", message: "A valid user session is required." },
        401,
      );
    }

    let profileResult;
    markStage("authenticated_profile_lookup_started");
    try {
      profileResult = await ctx.supabase
        .from("profiles")
        .select("role")
        .eq("id", userId)
        .maybeSingle();
    } catch (error) {
      logDiagnosticError("authenticated_profile_lookup_failed", error);
      return response(
        { status: "error", message: "Unable to verify this account." },
        500,
      );
    }
    if (!isSupabaseQueryResult(profileResult)) {
      markStage("authenticated_profile_lookup_completed", {
        result: "malformed",
      });
      return response(
        { status: "error", message: "Unable to verify this account." },
        500,
      );
    }
    if (profileResult.error !== null) {
      logDiagnosticError(
        "authenticated_profile_lookup_failed",
        profileResult.error,
      );
      return response(
        { status: "error", message: "Unable to verify this account." },
        500,
      );
    }
    if (profileResult.data === null) {
      markStage("authenticated_profile_lookup_completed", {
        result: "not_found",
      });
      return response(
        { status: "error", message: "The account profile was not found." },
        404,
      );
    }
    if (
      !isRecord(profileResult.data) ||
      typeof profileResult.data.role !== "string"
    ) {
      markStage("authenticated_profile_lookup_completed", {
        result: "malformed",
      });
      return response(
        { status: "error", message: "Unable to verify this account." },
        500,
      );
    }
    markStage("authenticated_profile_lookup_completed", { result: "found" });
    if (profileResult.data.role !== "farmer") {
      markStage("authenticated_user_rejected", { reason: "role" });
      return response(
        { status: "error", message: "This action is only available to farmers." },
        403,
      );
    }
    markStage("authenticated_user_verified");

    let farmerResult;
    markStage("farmer_profile_lookup_started");
    try {
      farmerResult = await ctx.supabase
        .from("farmer_profiles")
        .select("id,user_id")
        .eq("user_id", userId)
        .maybeSingle();
    } catch (error) {
      logDiagnosticError("farmer_profile_lookup_failed", error);
      markStage("farmer_profile_lookup_completed", { result: "error" });
      return response(
        { status: "error", message: "Unable to load the farmer profile." },
        500,
      );
    }
    if (!isSupabaseQueryResult(farmerResult)) {
      markStage("farmer_profile_lookup_completed", { result: "malformed" });
      return response(
        { status: "error", message: "Unable to load the farmer profile." },
        500,
      );
    }
    if (farmerResult.error !== null) {
      logDiagnosticError(
        "farmer_profile_lookup_failed",
        farmerResult.error,
      );
      markStage("farmer_profile_lookup_completed", { result: "error" });
      return response(
        { status: "error", message: "Unable to load the farmer profile." },
        500,
      );
    }

    const farmerProfile = farmerResult.data;
    if (farmerProfile === null) {
      markStage("farmer_profile_lookup_completed", { result: "not_found" });
      return response(
        { status: "error", message: "The farmer profile was not found." },
        404,
      );
    }
    if (
      !isRecord(farmerProfile) ||
      typeof farmerProfile.id !== "string" ||
      farmerProfile.id.length === 0 ||
      farmerProfile.user_id !== userId
    ) {
      markStage("farmer_profile_lookup_completed", { result: "malformed" });
      return response(
        { status: "error", message: "Unable to identify the farmer profile." },
        500,
      );
    }
    markStage("farmer_profile_lookup_completed", { result: "found" });
    const updateFarmerProfile = async (
      values: Record<string, unknown>,
      expectedCurrentLocation: string | null,
      expectedSavedLocation: string,
    ): Promise<ProfileUpdateResult> => {
      try {
        let query = ctx.supabaseAdmin
          .from("farmer_profiles")
          .update(values)
          .eq("id", farmerProfile.id)
          .eq("user_id", userId);
        if (expectedCurrentLocation === null) {
          query = query.is("location", null);
        } else {
          query = query.eq("location", expectedCurrentLocation);
        }

        const { data, error } = await query
          .select("id,location")
          .maybeSingle();
        if (error) {
          console.error(JSON.stringify({
            event: "geocode-farmer-location",
            stage: currentStage,
            operation: "farmer_profile_update",
            error_origin: "query",
            ...safeQueryErrorDetails(error),
          }));
          return "error";
        }
        if (!data) {
          return "location_changed";
        }
        if (
          data.id !== farmerProfile.id ||
          data.location !== expectedSavedLocation
        ) {
          return "location_changed";
        }
        return "saved";
      } catch (error) {
        logDiagnosticError(
          currentStage,
          error,
          {
            operation: "farmer_profile_update",
            error_origin: "exception",
          },
        );
        return "error";
      }
    };

    const locationChanged = (): Response =>
      response(
        {
          status: "location_changed",
          message: "The saved location changed. Please submit it again.",
        },
        409,
      );

    const persistOutcome = async (
      status: Exclude<GeocodingStatus, "success">,
      message: string,
    ): Promise<Response> => {
      markStage("final_outcome_persistence_started", { outcome: status });
      const updateResult = await updateFarmerProfile(
        {
          latitude: null,
          longitude: null,
          geocoding_status: status,
        },
        location,
        location,
      );
      markStage("final_outcome_persistence_completed", {
        outcome: status,
        result: updateResult,
      });
      if (updateResult === "location_changed") {
        return locationChanged();
      }
      if (updateResult === "error") {
        return response(
          { status: "error", message: "Unable to save the geocoding status." },
          500,
        );
      }
      return response({ status, message });
    };

    markStage("initial_compare_and_set_started");
    const saveResult = await updateFarmerProfile({
      location,
      latitude: null,
      longitude: null,
      geocoding_status: "pending",
    }, expectedLocation, location);
    markStage("initial_compare_and_set_completed", { result: saveResult });
    if (saveResult === "location_changed") {
      return locationChanged();
    }
    if (saveResult === "error") {
      return response(
        { status: "error", message: "Unable to save the farmer location." },
        500,
      );
    }

    let apiKey: string | undefined;
    markStage("geoapify_configuration_started");
    try {
      apiKey = Deno.env.get("GEOAPIFY_API_KEY");
    } catch (error) {
      logDiagnosticError("geoapify_configuration_unavailable", error);
      markStage("geoapify_configuration_completed", {
        configured: false,
      });
      return await persistOutcome(
        "failed",
        "Geocoding is not configured.",
      );
    }
    if (!apiKey) {
      markStage("geoapify_configuration_completed", {
        configured: false,
      });
      return await persistOutcome(
        "failed",
        "Geocoding is not configured.",
      );
    }
    markStage("geoapify_configuration_completed", { configured: true });

    const geocodingUrl = new URL(
      "https://api.geoapify.com/v1/geocode/search",
    );
    geocodingUrl.searchParams.set("text", location);
    geocodingUrl.searchParams.set("filter", "countrycode:ph");
    geocodingUrl.searchParams.set("format", "json");
    geocodingUrl.searchParams.set("limit", "5");
    geocodingUrl.searchParams.set("apiKey", apiKey);

    let geoResponse: Response;
    markStage("geoapify_request_started");
    try {
      geoResponse = await fetch(geocodingUrl, {
        signal: AbortSignal.timeout(10_000),
      });
    } catch (error) {
      logDiagnosticError(
        "geoapify_request_completed",
        error,
        { result: "request_error" },
      );
      return await persistOutcome(
        "failed",
        "The geocoding service could not be reached.",
      );
    }
    markStage("geoapify_request_completed", {
      http_status: geoResponse.status,
      ok: geoResponse.ok,
    });
    if (!geoResponse.ok) {
      return await persistOutcome(
        "failed",
        "The geocoding service could not process the location.",
      );
    }

    let geoData: unknown;
    try {
      geoData = await geoResponse.json();
    } catch (error) {
      logDiagnosticError("geoapify_response_parse_failed", error);
      return await persistOutcome(
        "failed",
        "The geocoding service returned an invalid response.",
      );
    }
    if (!isRecord(geoData) || !Array.isArray(geoData.results)) {
      markStage("geoapify_response_validation", { result: "malformed" });
      return await persistOutcome(
        "failed",
        "The geocoding service returned an invalid response.",
      );
    }
    if (geoData.results.length === 0) {
      markStage("geoapify_response_validation", { result: "no_results" });
      return await persistOutcome(
        "failed",
        "No usable match was found for the location.",
      );
    }
    const acceptedCandidates: Array<{
      latitude: number;
      longitude: number;
    }> = [];
    for (const candidate of geoData.results) {
      if (!isRecord(candidate) || candidate.country_code !== "ph") {
        continue;
      }

      const latitude = candidate.lat;
      const longitude = candidate.lon;
      const rank = candidate.rank;
      if (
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
        rank.match_type !== ACCEPTED_MATCH_TYPE ||
        rank.confidence < MIN_ACCEPTED_CONFIDENCE
      ) {
        continue;
      }

      acceptedCandidates.push({ latitude, longitude });
    }

    const acceptedCandidate = acceptedCandidates[0];
    if (acceptedCandidates.length !== 1 || !acceptedCandidate) {
      const result = acceptedCandidates.length === 0
        ? "no_confident_candidate"
        : "multiple_confident_candidates";
      markStage("geoapify_response_validation", { result });
      return await persistOutcome(
        "needs_review",
        acceptedCandidates.length === 0
          ? "No result could be confidently accepted; the location needs manual review."
          : "Multiple results could be confidently accepted; the location needs manual review.",
      );
    }

    const { latitude, longitude } = acceptedCandidate;
    markStage("geoapify_response_validation", { result: "accepted" });

    markStage("final_outcome_persistence_started", { outcome: "success" });
    const updateResult = await updateFarmerProfile(
      {
        latitude,
        longitude,
        geocoding_status: "success",
      },
      location,
      location,
    );
    markStage("final_outcome_persistence_completed", {
      outcome: "success",
      result: updateResult,
    });
    if (updateResult === "location_changed") {
      return locationChanged();
    }
    if (updateResult === "error") {
      return response(
        { status: "error", message: "Unable to save the geocoding result." },
        500,
      );
    }

    return response({
      status: "success",
      message: "Farmer location coordinates were saved.",
      latitude,
      longitude,
    });
  } catch (error) {
    logDiagnosticError(currentStage, error);
    return response(
      { status: "error", message: "Unable to process the farmer location." },
      500,
    );
  }
});

export default { fetch: supabaseHandler };
