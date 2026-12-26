"""Names in one place. When a model is retired, change one line here."""

# ----------------------------------------------------------------------------------- models
# Both answered on Free Edition in December 2026. The names are Unity Gateway model services.
MODEL = "system.ai.gpt-oss-120b"
SECOND_MODEL = "system.ai.qwen3-next-80b-a3b-instruct"
EMBEDDING_MODEL = "databricks-gte-large-en"        # AI Search takes the serving endpoint name
EMBEDDING_SERVICE = "system.ai.gte-large-en"       # the same model, called through Unity Gateway
GATEWAY_PATH = "/ai-gateway/mlflow/v1"             # comes after the workspace address
SECONDS_BETWEEN_CALLS = 1.2                        # Free Edition refuses bursts

# ----------------------------------------------------------------------------------- places
CATALOG = "lakeshore_context"                      # used when you may create a catalog
FALLBACK_CATALOG, FALLBACK_PREFIX = "workspace", "lakeshore_context_"
SCHEMAS = {
    "bare": "The source tables: short names, codes, no comments",
    "documented": "The same tables with comments and keys, and the metric views",
    "shop": "Clean tables for the truth queries. A model must never see them",
    "knowledge": "Documents and chunks",
    "lab": "The question bank and every answer of every experiment",
}


class Places:
    """Where the objects live: `Places(spark).name("bare")` is `lakeshore_context.bare`."""

    def __init__(self, spark, create=False):
        catalogs = {row[0] for row in spark.sql("SHOW CATALOGS").collect()}
        if create and CATALOG not in catalogs:
            try:
                spark.sql(f"CREATE CATALOG {CATALOG}")
                catalogs.add(CATALOG)
            except Exception as error:                        # no right to create one
                print(f"No catalog of our own, using {FALLBACK_CATALOG}: {str(error)[:120]}")
        own = CATALOG in catalogs
        self.catalog = CATALOG if own else FALLBACK_CATALOG
        self.prefix = "" if own else FALLBACK_PREFIX

    def name(self, schema):
        """The full name of one of the SCHEMAS."""
        return f"{self.catalog}.{self.prefix}{schema}"

    def files(self):
        """The folder with the documents."""
        return f"/Volumes/{self.catalog}/{self.prefix}knowledge/files"
