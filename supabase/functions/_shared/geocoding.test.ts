import { assertEquals } from "jsr:@std/assert@1";
import { selectUniqueGeocodingMatch } from "./geocoding.ts";

const policy = {
  acceptedMatchType: "full_match",
  minimumConfidence: 0.9,
};

const match = (
  latitude: number,
  longitude: number,
  confidence: number,
  matchType = "full_match",
) => ({
  country_code: "ph",
  lat: latitude,
  lon: longitude,
  rank: { confidence, match_type: matchType },
});

Deno.test("selects one reliable match from multiple weaker candidates", () => {
  const selected = match(13.6218, 123.1948, 0.96);
  const result = selectUniqueGeocodingMatch(
    [
      match(13.6, 123.2, 0.72),
      selected,
      match(13.7, 123.3, 0.84, "match_by_building"),
    ],
    policy,
  );

  assertEquals(result, selected);
});

Deno.test("requires review when multiple results meet the acceptance policy", () => {
  const result = selectUniqueGeocodingMatch(
    [
      match(13.6218, 123.1948, 0.96),
      match(13.624, 123.198, 0.94),
    ],
    policy,
  );

  assertEquals(result, null);
});

Deno.test("requires review when no result meets the acceptance policy", () => {
  const result = selectUniqueGeocodingMatch(
    [
      match(13.6218, 123.1948, 0.89),
      match(13.624, 123.198, 0.93, "match_by_building"),
    ],
    policy,
  );

  assertEquals(result, null);
});
