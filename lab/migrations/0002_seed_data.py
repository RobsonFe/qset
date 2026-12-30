import logging
from contextlib import contextmanager

from django.db import migrations

from ._seed_data import seed


@contextmanager
def quiet_sql_log():
    """O seed executa milhares de queries; não as imprime mesmo com DEBUG_SQL ligado."""
    logger = logging.getLogger("django.db.backends")
    previous = logger.level
    logger.setLevel(logging.WARNING)
    try:
        yield
    finally:
        logger.setLevel(previous)


def run_seed(apps, schema_editor):
    with quiet_sql_log():
        seed(apps, using=schema_editor.connection.alias)


class Migration(migrations.Migration):
    dependencies = [("lab", "0001_initial")]

    # Reverter não apaga dados. Para recomeçar do zero: "migrate lab zero" e "migrate".
    operations = [migrations.RunPython(run_seed, migrations.RunPython.noop)]
