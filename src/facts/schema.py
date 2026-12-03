# Field IDs are persistent Iceberg identities. Append new fields; never reorder
# or reuse an existing position. All source dates are normalized to UTC on load.
PROVENANCE = (
    ("statement_id", "string"),
    ("source_url", "string"),
    ("source_version", "string"),
    ("content_sha256", "string"),
    ("published_at", "timestamp"),
    ("observed_at", "timestamp"),
)
FIELDS = {
    "services": (
        ("service", "string"),
        ("pricing_offer", "string"),
        ("regional_service_code", "string"),
        ("regional_table_name", "string"),
    ),
    "announcements": (
        ("announcement", "string"),
        ("service", "string"),
        ("announcement_source", "string"),
    ),
    "sources": (
        ("source_id", "string"),
        ("source_type", "string"),
        ("license_class", "string"),
        ("fetch_method", "string"),
        ("registered_url", "string"),
    ),
    "availability_statements": (
        ("service", "string"),
        ("announcement", "string"),
        ("region", "string"),
        ("status", "string"),
        ("source_parameter", "string"),
        ("source_modified_at", "timestamp"),
    ),
    "release_status_statements": (("announcement", "string"), ("status", "string")),
    "price_statements": (
        ("offer_code", "string"),
        ("sku", "string"),
        ("rate_code", "string"),
        ("offer_term_code", "string"),
        ("term_type", "string"),
        ("region", "string"),
        ("usage_type", "string"),
        ("operation", "string"),
        ("unit", "string"),
        ("usd", "decimal(38,18)"),
        ("starting_range", "string"),
        ("ending_range", "string"),
        ("effective_at", "timestamp"),
    ),
}
