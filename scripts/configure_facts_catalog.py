"""Register only the deployed Facts table bucket with Glue in us-east-1."""

import argparse

import boto3


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--regional-integration",
        action="store_true",
        help="Register the regional bucket/* federation required by Context instead of the single-bucket Athena catalog",
    )
    args = parser.parse_args()
    session = boto3.Session(region_name="us-east-1")
    stack = session.client("cloudformation").describe_stacks(StackName="Facts")[
        "Stacks"
    ][0]
    bucket = next(
        o["OutputValue"]
        for o in stack["Outputs"]
        if o["OutputKey"] == "FactTableBucketArn"
    )
    name = "s3tablescatalog" if args.regional_integration else "managed-context-facts"
    if args.regional_integration:
        bucket = bucket.rsplit("/", 1)[0] + "/*"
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
