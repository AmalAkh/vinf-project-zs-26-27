
import sys
import json
import os
from pathlib import Path

import lucene
from java.lang import Double
from java.nio.file import Paths
from java.text import NumberFormat
from java.util import HashMap, Locale
from org.apache.lucene.analysis.en import EnglishAnalyzer
from org.apache.lucene.analysis.standard import StandardAnalyzer
from org.apache.lucene.document import (
    Document,
    TextField,
    StringField,
    IntField,
    LongField,
    DoublePoint,
    StoredField,
    Field,
)
from org.apache.lucene.index import IndexWriter, IndexWriterConfig, DirectoryReader
from org.apache.lucene.store import FSDirectory
from org.apache.lucene.search import IndexSearcher, BooleanQuery, BooleanClause, BoostQuery
from org.apache.lucene.queryparser.flexible.standard import StandardQueryParser
from org.apache.lucene.queryparser.flexible.standard.config import PointsConfig



DATA_DIR = Path("/input/joined_data")
INDEX_DIR = Path("/output/index")

# Start Java Virtual Machine
lucene.initVM(vmargs=["-Djava.awt.headless=true"])

# Fields requiring exact matching
EXACT_FIELDS = {
    "title_key", "country", "categories"
}

# Numeric fields
INTEGER_FIELDS = {"year"}
DOUBLE_FIELDS = {
    "maximum_speed_kph",
    "service_ceiling_m",
    "operational_range_km",
    "rate_of_climb_m_per_min",
    "length_m",
    "width_m",
    "height_m",
    "empty_weight_kg",
    "mtow_kg",
    "cruise_speed_kph",
}

# Text field
TEXT_FIELDS = {
    "propulsion", "armament", "variants",
    "content_clear"
}

def flatten(data, prefix=""):
    """Convert nested JSON fields into dotted names."""
    for key, value in data.items():
        name = f"{prefix}.{key}" if prefix else key

        if name == "variants":
            if isinstance(value, dict):
                variants = (
                    f"{variant_name} {description or ''}".strip()
                    for variant_name, description in value.items()
                )
            elif isinstance(value, list):
                variants = (str(variant) for variant in value if variant)
            else:
                variants = [str(value)]
            variant_text = " ".join(variants)
            if variant_text:
                yield name, variant_text
        elif isinstance(value, dict):
            yield from flatten(value, name)
        elif isinstance(value, list):
            for item in value:
                if isinstance(item, dict):
                    yield from flatten(item, name)
                else:
                    yield name, item
        else:
            yield name, value


def create_document(record):
    doc = Document()

    for name, value in flatten(record):
        if value is None or value == "":
            continue

        if name in INTEGER_FIELDS:
            try:
                doc.add(IntField(name, int(value), Field.Store.YES))
            except (ValueError, TypeError):
                continue

        elif name in DOUBLE_FIELDS:
            try:
                numeric_value = float(value)
                doc.add(DoublePoint(name, numeric_value))
                doc.add(StoredField(name, numeric_value))
            except (ValueError, TypeError):
                continue

        elif name == "categories":
            for category in str(value).split(";"):
                category = category.strip()
                if category:
                    doc.add(StringField(
                        name, category, Field.Store.YES
                    ))
                    doc.add(TextField(
                        name+"_not_exact", category, Field.Store.NO
                    ))

        elif name in EXACT_FIELDS:
            doc.add(StringField(name, str(value), Field.Store.YES))

        elif name in TEXT_FIELDS:
            doc.add(TextField(name, str(value), Field.Store.YES))

        else:
            doc.add(TextField(name, str(value), Field.Store.YES))

    return doc


def document_dedupe_key(record):
    """Return a stable identity for a joined record."""
    title_key = record.get("title_key")
    if title_key is not None and str(title_key).strip():
        return str(title_key).strip().casefold()

    title = record.get("title")
    if title is not None and str(title).strip():
        return str(title).strip().casefold()

    # Records without a title can still be de-duplicated when their contents
    # are identical.
    return json.dumps(record, sort_keys=True, ensure_ascii=False)


def create_query_parser(analyzer):
    parser = StandardQueryParser(analyzer)

    number_format = NumberFormat.getInstance(Locale.US)
    points_config_map = HashMap()
    for name in DOUBLE_FIELDS:
        points_config_map.put(name, PointsConfig(number_format, Double.class_))
    parser.setPointsConfigMap(points_config_map)

    return parser


def index_documents():
    INDEX_DIR.mkdir(parents=True, exist_ok=True)

    directory = FSDirectory.open(Paths.get(str(INDEX_DIR)))
    config = IndexWriterConfig(StandardAnalyzer())
    config.setOpenMode(IndexWriterConfig.OpenMode.CREATE)

    writer = IndexWriter(directory, config)
    count = 0
    skipped_duplicates = 0
    seen_keys = set()

    try:
        for file_path in DATA_DIR.glob("*.json"):
            with file_path.open(encoding="utf-8") as f:
                for line in f:
                    if not line.strip():
                        continue

                    record = json.loads(line)
                    dedupe_key = document_dedupe_key(record)
                    if dedupe_key in seen_keys:
                        skipped_duplicates += 1
                        continue

                    seen_keys.add(dedupe_key)
                    writer.addDocument(create_document(record))
                    count += 1

        writer.commit()
    finally:
        writer.close()
        directory.close()

    print(
        f"Indexed {count} documents; skipped {skipped_duplicates} duplicates."
    )


def search_documents(query_text):
    directory = FSDirectory.open(Paths.get(str(INDEX_DIR)))
    reader = DirectoryReader.open(directory)

    searcher = IndexSearcher(reader)
    analyzer = EnglishAnalyzer()
    parser = create_query_parser(analyzer)

    field_boosts = {
        "title": 2.0,
        "content_clear": 1.0,
        "armament": 2.0,
        "categories": 2.0,
        "categories_not_exact": 1.5,
        "country": 2.0,
        "propulsion": 1.5,
        "variants": 2.0,
    }
    query_builder = BooleanQuery.Builder()
    for field_name, boost in field_boosts.items():
        field_query = parser.parse(query_text, field_name)
        query_builder.add(
            BoostQuery(field_query, boost),
            BooleanClause.Occur.SHOULD,
        )
    query = query_builder.build()

    results = searcher.search(query, 10)

    # Lucene 10 API
    stored_fields = searcher.storedFields()

    print(f"Returned {len(results.scoreDocs)} matching documents.")

    for hit in results.scoreDocs:
        doc = stored_fields.document(hit.doc)

        print("---")

        print("Title:", doc.get("title"))
        print("Categories:", doc.get("categories"))
        print("Country:", doc.get("country"))

      


        print("Score:", hit.score)
    

    reader.close()
    directory.close()


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python search.py index")
        print('   or: python search.py search "query"')
        sys.exit(1)

    if sys.argv[1] == "index":
        index_documents()
    elif sys.argv[1] == "search" and len(sys.argv) > 2:
        search_documents(" ".join(sys.argv[2:]))
    else:
        print("Invalid command")
        sys.exit(1)
