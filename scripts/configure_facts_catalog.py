"""Register only the deployed Facts table bucket with Glue in us-east-1."""

import boto3


def main():
    session = boto3.Session(region_name="us-east-1")
    stack = session.client("cloudformation").describe_stacks(StackName="Facts")[
        "Stacks"
    ][0]
    bucket = next(
        o["OutputValue"]
        for o in stack["Outputs"]
        if o["OutputKey"] == "FactTableBucketArn"
    )
    name = "managed-context-facts"
    catalog = session.client("glue")
    federation = {"Identifier": bucket, "ConnectionName": "aws:s3tables"}
    permissions = [
        {
            "Principal": {"DataLakePrincipalIdentifier": "IAM_ALLOWED_PRINCIPALS"},
            "Permissions": ["ALL"],
        }
    ]
    try:
        catalog.create_catalog(
            Name=name,
            CatalogInput={
                "FederatedCatalog": federation,
                "CreateDatabaseDefaultPermissions": permissions,
                "CreateTableDefaultPermissions": permissions,
                "AllowFullTableExternalDataAccess": "True",
            },
            Tags={"project": "managed-context"},
        )
    except catalog.exceptions.AlreadyExistsException:
        pass
    existing = catalog.get_catalog(CatalogId=name)["Catalog"]["FederatedCatalog"]
    if any(existing.get(key) != value for key, value in federation.items()):
        raise RuntimeError("Existing Glue catalog does not point to the Facts bucket")


if __name__ == "__main__":
    main()
