-- Coverage in this deployment, not evidence that AWS charges nothing.
-- Rank the registry first so superseded service-to-offer mappings cannot
-- turn into spurious gaps after a registry refresh.
WITH ranked_services AS (
    SELECT s.*, row_number() OVER (
        PARTITION BY service ORDER BY observed_at DESC, statement_id DESC
    ) AS registry_rank
    FROM release_radar.services s
)
SELECT s.service, s.pricing_offer,
       CASE WHEN s.pricing_offer IS NULL THEN 'no_registered_offer'
            ELSE 'no_loaded_price' END AS gap,
       s.source_url, s.source_version, s.content_sha256, s.observed_at
FROM ranked_services s
WHERE s.registry_rank = 1
  AND NOT EXISTS (
      SELECT 1 FROM release_radar.price_statements p WHERE p.offer_code = s.pricing_offer
  )
ORDER BY s.service
