from datetime import UTC, datetime

from facts.ssm import statements


def test_ssm_shared_codes_duplicate_pages_and_versions():
    registry = {
        "services": {key: {"regional_service_code": "shared"} for key in ("a", "b")},
        "sources": {
            "ssm-service-catalog": {
                "url": "https://example.org",
                "parameter_path": "/catalog",
            }
        },
    }
    parameter = {
        "Name": "/catalog/shared/regions/example-1",
        "Value": "example-1",
        "Version": 1,
        "LastModifiedDate": datetime(2026, 1, 1, tzinfo=UTC),
    }

    class Client:
        def get_paginator(self, operation):
            assert operation == "get_parameters_by_path"
            return self

        def paginate(self, **kwargs):
            assert kwargs == {"Path": "/catalog/shared/regions", "Recursive": False}
            return [
                {"Parameters": []},
                {"Parameters": [parameter]},
                {"Parameters": [parameter]},
            ]

    def ids(time):
        rows = list(statements(registry, Client(), time))
        assert sorted(row["service"] for row in rows) == ["a", "b"]
        return {row["statement_id"] for row in rows}

    original = ids("first")
    assert ids("later") == original
    parameter["Version"] = 2
    assert ids("later").isdisjoint(original)
