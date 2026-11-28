"""Extract aircraft pages from the local raw HTML corpus with PySpark."""

import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

# Make the project package visible to the driver and the local Python workers.
project_python_path = str(PROJECT_ROOT)
existing_python_path = os.environ.get("PYTHONPATH")
os.environ["PYTHONPATH"] = os.pathsep.join(
    path for path in (project_python_path, existing_python_path) if path
)
if project_python_path not in sys.path:
    sys.path.insert(0, project_python_path)

from pyspark.sql import SparkSession, functions as F
from pyspark.sql.types import (
    ArrayType,
    MapType,
    StringType,
    StructField,
    StructType,
)

from src.extraction.extractors import Extractor


INPUT_FILES_FOLDER = PROJECT_ROOT / "data" / "raw_data"
OUTPUT_PATH = PROJECT_ROOT / "data" / "output" / "ships.json"

EXTRACTION_SCHEMA = StructType(
    [
        StructField("title", StringType()),
        StructField("year", StringType()),
        StructField("country", StringType()),
        StructField("content_clear", StringType()),
        StructField("content_raw", StringType()),
        StructField("original_link", StringType()),
        StructField("links", MapType(StringType(), StringType())),
        StructField("variants", ArrayType(StringType())),
        StructField("paramaters", MapType(StringType(), StringType())),
        StructField("operators", ArrayType(StringType())),
        StructField("role", ArrayType(StringType())),
        StructField("armament", StringType()),
        StructField("propulsion", StringType()),
    ]
)


def _extract_page(source: str) -> dict | None:
    return Extractor("", "").extract_data_from_page(source)


def main() -> None:
    if not INPUT_FILES_FOLDER.is_dir():
        raise FileNotFoundError(f"Input folder does not exist: {INPUT_FILES_FOLDER}")

    spark = (
        SparkSession.builder.appName("DomainSiteExtraction")
        .master("local[*]")
        .config("spark.driver.host", "127.0.0.1")
        .config("spark.driver.bindAddress", "127.0.0.1")
        .config("spark.sql.shuffle.partitions", "8")
        .getOrCreate()
    )


    
    source_df = spark.read.option("wholetext", True).text(str(INPUT_FILES_FOLDER))
    extract_page = F.udf(_extract_page, EXTRACTION_SCHEMA)

    extracted_df = (
        source_df.select(
            F.input_file_name().alias("source_file"),
            extract_page(F.col("value")).alias("extracted"),
        )
        .select("source_file", "extracted.*")
    )

    extracted_df.write.mode("overwrite").json(str(OUTPUT_PATH))
   


if __name__ == "__main__":
    main()
