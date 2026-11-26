from django.db.backends.postgresql.base import DatabaseWrapper as PostgreSQLWrapper
from django.db.backends.postgresql.features import DatabaseFeatures


class ArborizaFeatures(DatabaseFeatures):
    minimum_database_version = (16,)


class DatabaseWrapper(PostgreSQLWrapper):
    features_class = ArborizaFeatures
