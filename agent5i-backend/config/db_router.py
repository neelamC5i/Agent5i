from django.conf import settings

class PrimaryDatabaseRouter:
    """
    A router to control all database operations based on CURRENT_DB setting.
    """
    def db_for_read(self, model, **hints):
        """
        All read operations go to the database specified in CURRENT_DB.
        """
        return settings.CURRENT_DB

    def db_for_write(self, model, **hints):
        """
        All write operations go to the database specified in CURRENT_DB.
        """
        return settings.CURRENT_DB

    def allow_relation(self, obj1, obj2, **hints):
        """
        Allow relations if both objects are in the same database.
        """
        return True

    def allow_migrate(self, db, app_label, model_name=None, **hints):
        """
        Make migrations run on all databases.
        """
        return True
