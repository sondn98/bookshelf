from django.db import migrations

# Fails loudly if the SQLite build lacks FTS5 (HLD R-7).
CREATE = """
CREATE VIRTUAL TABLE post_search USING fts5(
    title, summary, body, tags,
    tokenize = 'unicode61 remove_diacritics 2'
);
"""


class Migration(migrations.Migration):
    dependencies = [("blog", "0001_initial")]

    operations = [migrations.RunSQL(CREATE, reverse_sql="DROP TABLE post_search;")]
