# Machine-readable AWS sources

**Verified by fetching:** 2026-12-01. These are the inputs for the source registry (spec §8.2, §9).

## Source registry candidates

| Source | Endpoint | Format | Version signal | Notes |
|---|---|---|---|---|
| **What's New (JSON)** | `https://aws.amazon.com/api/dirs/items/search?item.directoryId=whats-new-v2&sort_by=item.additionalFields.postDateTime&sort_order=desc&item.locale=en_US&size=200&page=N` | JSON | `dateUpdated` | Explicitly allowed by robots.txt. Max 200 items per page; ~23.7k total. Filter by service tag, e.g. `&tags.id=whats-new-v2%23general-products%23amazon-bedrock`. No date filter: sort and page until older than the cutoff. Fields: `headline`, `headlineUrl` (relative), `postDateTime`, `postBody` (HTML), `tags[]`. |
| What's New (RSS) | `https://aws.amazon.com/about-aws/whats-new/recent/feed/` | RSS 2.0 | — | Latest 100 items only. |
| **News Blog (RSS)** | `https://aws.amazon.com/blogs/aws/feed/`; re:Invent category: `/blogs/aws/category/events/reinvent/feed/` | RSS with full `content:encoded` | — | Latest 20 only. |
| Blogs (JSON) | `api/dirs/items/search?item.directoryId=blog-posts&sort_by=item.additionalFields.createdDate…` | JSON | `modifiedDate` | All AWS blogs. |
| **re:Invent 2026 news briefing** | `https://www.aboutamazon.com/news/aws/aws-re-invent-2026-ai-news-updates` | HTML + JSON-LD | `dateModified` | Live day-by-day list; the best scoping seed. aboutamazon `Crawl-delay: 10`. Discover related posts through `aboutamazon.com/sitemap.xml` (`<lastmod>`). |
| re:Invent roundup | `/blogs/aws/top-announcements-of-aws-reinvent-2026/` | HTML | — | **Not published yet** (404). Poll it; the 2025 equivalent uses the same pattern. |
| **AWS docs (markdown)** | Swap `.html` for `.md` on any docs page | `text/markdown` | `ETag`/`Last-Modified` or content hash | Also `docs.aws.amazon.com/llms.txt`, `/llms-full.txt` and per-guide `llms.txt`. Sitemaps have no `lastmod`. |
| Docs release notes | Per-guide RSS, e.g. `/lambda/latest/dg/lambda-updates.rss` | RSS | `pubDate` | Page names vary by guide; discover them from the table of contents. |
| **Price List Bulk API** | `https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/index.json` → per-service `current/index.json` / `.csv` | JSON/CSV | version id / `versionEffectiveBeginDate` | 276 offers; no credentials. |
| Price List Query API | `aws pricing get-products --service-code X` | JSON | — | Needs credentials. |
| **Regional table (JSON)** | `https://api.regional-table.region-services.aws.a2z.com/index.json` | JSON | `Last-Modified` | 5,970 rows / 200 services. States it's "intended for use only on aws.amazon.com". Lags new launches. |
| SSM global-infrastructure params | `aws ssm get-parameters-by-path --path /aws/service/global-infrastructure/services/<svc>/regions` | Parameters | `Version`, `LastModifiedDate` | Needs credentials (free). 408 service codes. Lags new launches. |

## Freshness gaps on launch day (2026-12-01)

This is the central demo point: the official sources **disagree on launch day**, and that's exactly what the graph should record.

- **AWS Context:** GA today. Pricing API ✅ same day. Regional table ❌. SSM ❌.
- **AWS Assurance:** GA today. Pricing API ❌. Regional table ❌. SSM ❌. Docs ✅.
- **Kiro, AgentCore:** in pricing and the regional table. Kiro is not in SSM.
- For new launches, the region list in the What's New `postBody` is often the **only** availability source.

## Gotchas
- What's New year tags are unreliable, and the `aws-reinvent` campaign tag covers only 4 items, so it can't be used for scoping.
- The legacy `whats-new` directory returns stale 2024 data. Use `whats-new-v2`.
- HTML pricing tables render client-side from undocumented `b0.p.awsstatic.com` JSON. Prefer the Bulk API.

## Licensing and redistribution (public repo)

| Content | Terms | Repo policy |
|---|---|---|
| docs.aws.amazon.com | **CC-BY-SA-4.0** (code samples MIT-0) | Excerpts OK with attribution and share-alike |
| What's New, blogs, pricing pages, marketing | [AWS Site Terms](https://aws.amazon.com/terms/): personal use; excludes data mining and derivative/commercial use without consent | **Don't commit corpus text.** Commit the source registry, URLs, metadata and code. The corpus lives only in the deployer's S3 bucket. |
| Pricing JSON | "Informational purposes only" | Same as above |
| aboutamazon.com | Not reviewed | Treat as restrictive |

robots.txt allows `/api/dirs/items/search`, 2025–2026 What's New posts, and docs `.md`/`llms.txt`. It disallows `/blogs/*/tag/`.

**Action:** have someone review the Site Terms before running a *public* hosted demo that serves excerpts. The reference
architecture itself, deployed by each user into their own account, is lower risk.

## Provenance field mapping

| Field | Source |
|---|---|
| Source URL | `headlineUrl` / `link` / docs URL |
| Publication date | `postDateTime` / `pubDate` / JSON-LD `datePublished` |
| Retrieval date | Our fetch timestamp |
| Content version | `dateUpdated` / `modifiedDate` / `ETag` / pricing version / SSM `Version`, plus our SHA-256 of normalised content |
