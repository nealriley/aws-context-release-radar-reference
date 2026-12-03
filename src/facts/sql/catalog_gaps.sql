-- Compare the first completed regional-table and SSM extracts loaded for F3.
-- Supply the observed_at timestamps from the two validated inputs, in UTC.
-- Absence is a catalog coverage gap, not a claim that the service is unavailable.
WITH regional AS (
    SELECT service, region, source_url, source_version, observed_at, content_sha256
    FROM release_radar.availability_statements
    WHERE status = 'listed' AND source_parameter IS NULL AND observed_at = ?
), ssm AS (
    SELECT service, region, source_url, source_version, observed_at, content_sha256
    FROM release_radar.availability_statements
    WHERE status = 'listed' AND source_parameter IS NOT NULL AND observed_at = ?
)
SELECT COALESCE(r.service, s.service) AS service, COALESCE(r.region, s.region) AS region,
       CASE WHEN r.service IS NULL THEN 'ssm_only' ELSE 'regional_table_only' END AS listing,
       COALESCE(r.source_url, s.source_url) AS source_url,
       COALESCE(r.source_version, s.source_version) AS source_version,
       COALESCE(r.observed_at, s.observed_at) AS observed_at,
       COALESCE(r.content_sha256, s.content_sha256) AS content_sha256
FROM regional r FULL OUTER JOIN ssm s ON r.service = s.service AND r.region = s.region
WHERE r.service IS NULL OR s.service IS NULL
ORDER BY service, region
