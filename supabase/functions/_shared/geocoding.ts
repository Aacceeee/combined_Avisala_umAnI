type GeocodingMatchPolicy = {
  acceptedMatchType: string;
  minimumConfidence: number | null;
};

const isRecord = (value: unknown): value is Record<string, unknown> =>
  typeof value === "object" && value !== null && !Array.isArray(value);

function isAcceptedMatch(
  value: unknown,
  policy: GeocodingMatchPolicy,
): value is Record<string, unknown> {
  if (!isRecord(value) || value.country_code !== "ph") return false;
  if (
    typeof value.lat !== "number" ||
    !Number.isFinite(value.lat) ||
    value.lat < -90 ||
    value.lat > 90 ||
    typeof value.lon !== "number" ||
    !Number.isFinite(value.lon) ||
    value.lon < -180 ||
    value.lon > 180 ||
    !isRecord(value.rank)
  ) {
    return false;
  }

  const { confidence, match_type: matchType } = value.rank;
  return typeof confidence === "number" &&
    Number.isFinite(confidence) &&
    confidence >= 0 &&
    confidence <= 1 &&
    matchType === policy.acceptedMatchType &&
    (
      policy.minimumConfidence === null ||
      confidence >= policy.minimumConfidence
    );
}

export function selectUniqueGeocodingMatch(
  results: unknown[],
  policy: GeocodingMatchPolicy,
): Record<string, unknown> | null {
  const acceptedMatches = results.filter((result) =>
    isAcceptedMatch(result, policy)
  );
  return acceptedMatches.length === 1 ? acceptedMatches[0] : null;
}
