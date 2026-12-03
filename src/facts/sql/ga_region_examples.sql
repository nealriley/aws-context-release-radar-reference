-- Announcement-level GA with an explicit region example in the same source version.
-- Returns historical observations and their version, not a current service-wide status.
SELECT DISTINCT a.service, a.announcement, r.region,
       g.source_url, g.published_at, g.observed_at, g.source_version, g.content_sha256
FROM release_radar.release_status_statements g
JOIN release_radar.availability_statements r
  ON r.announcement = g.announcement AND r.source_url = g.source_url
 AND r.source_version = g.source_version AND r.content_sha256 = g.content_sha256
JOIN release_radar.announcements a ON a.announcement = g.announcement
WHERE g.status = 'ga' AND r.status = 'region_example' AND r.region = 'eu-west-1'
ORDER BY a.service, a.announcement
