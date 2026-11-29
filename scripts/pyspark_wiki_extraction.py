from pyspark.sql import SparkSession
from pyspark.sql import functions as F
from pyspark.sql.types import (
    StructType,
    StructField,
    StringType,
    LongType,
    ArrayType
)
import os
from pathlib import Path

spark = (
    SparkSession.builder
    .appName("MyPySparkJob")
    .master("local[8]")
    .config("spark.driver.host", "127.0.0.1")
    .config("spark.driver.bindAddress", "127.0.0.1")
    .config("spark.sql.shuffle.partitions", "16")
    .config("spark.sql.mapKeyDedupPolicy", "LAST_WIN")
    .getOrCreate()
)

INPUT_FILES_PATH = "/Users/amalakhmadinurov/Desktop/ZS_2026_2027/VINF/Project/data/spark_input/"
INPUT_TEST_FILE_PATH = "/Users/amalakhmadinurov/Desktop/ZS_2026_2027/VINF/Project/data/spark_input/test_example/example.xml"

OUTPUT_FILES_PATH = "/Users/amalakhmadinurov/Desktop/ZS_2026_2027/VINF/Project/data/spark_output/"



def _template_body_pattern(max_nested_depth=8):
    """Build a Java-regex fragment for template contents with bounded nesting."""
    atom = r"[^{}]++|\{(?!\{)|\}(?!\})"
    for _ in range(max_nested_depth):
        atom = "(?:" + atom + r"|\{\{(?:" + atom + r")*+\}\})"
    return "(?:" + atom + ")*+"


BALANCED_TEMPLATE_BODY = _template_body_pattern()


REGEX_PATTERNS = {
    "INFOBOX_FIELDS":r"(?m)^[ \t]*\|[ \t]*([^=\r\n]+?)[ \t]*=[ \t]*(.*?)[ \t]*$",
    "INFOBOX":(
        r"(?is)\{\{\s*Infobox[ _]+aircraft\b("
        + BALANCED_TEMPLATE_BODY
        + r")\}\}"
    ),

    "SPECS":(
        r"(?is)\{\{\s*Aircraft[ _]+specs\b("
        + BALANCED_TEMPLATE_BODY
        + r")\}\}"
    ),
    
    "VARIANTS_SECTION": (
        r"(?ms)^[ \t]*==[ \t]*Variants[ \t]*==[ \t]*\r?\n"
        r"(.*?)"
        r"(?=^[ \t]*==(?!=)[^\r\n]*==[ \t]*\r?$|\z)"
    ),
    "VARIANT":(
        r"(?m)(?:'*)?[ \t]*;?[ \t]*(?:'*)([^'\n\r:]+)(?:'{2,3})?\n?\r?:[ \t]*(.*?)(?=,\s*;|$)"
    ),
    "AIRCRAFT":(
        r"(?i)\[\[\s*category\s*:"
        r"[^\]\|\n]*?"
        r"(aircraft|airplane|glider|helicopter)"
        r"[^\]\|\n]*?"
        r"\]\]"
    ),
    "INFOBOX_AIRCRAFT":(
        r"(?i)\{\{\s*infobox[\s_]+(aircraft|helicopter)\r?\n"
    ),
    "CATEGORIES":(
        r"(?s)\[\[Category:(.*?)\]\]"
    ),
    "CLEANING_GENERAL":(
        r"(?s)\{\{.*?\}\}|\[\[|\]\]|<ref\b[^>]*>.*?</ref>|<ref\b[^>]*/>|<!--.*-->|'''|<.*>.+</.*>|\n"
    ),
    "WIKI_FILE":(
        r"(?is)\[\[(?:File|Image):(?:[^\[\]]|\[\[[^\[\]]*\]\])*\]\]"
    ),
    "FIRST_SECTION":(
        r"(?is)\{\{\s*Infobox[ _]+aircraft\b"
        + BALANCED_TEMPLATE_BODY
        + r"\}\}[ \t]*\r?\n[ \t]*\r?\n(.*?\r?\n[ \t]*\r?\n)"
    ),
 "MIL_AIRCRAFT": (
    r"(?i)\b(?:"
    r"military|"
    r"fighter|"
    r"jet|"
    r"superiority|"
    r"multirole|"
    r"multi-role|"
    r"interceptor|"
    r"strike|"
    r"attack|"
    r"combat|"
    r"bomber|"
    r"strategic|"
    r"tactical|"
    r"reconnaissance|"
    r"surveillance|"
    r"warfare|"
    r"AWACS|"
    r"warplane|"
    r"warbird|"
    r"transport|"
    r"trainer|"
    r"carrier|"
    r"naval|"
    r"stealth|"
    r"supersonic|"
    r"airborne|"
    r"unmanned|"
    r"UCAV|"
    r"aircraft"
    r")\b"
)
}

schema = StructType([
    StructField("title", StringType()),
    StructField("ns", LongType()),
    StructField("id", LongType()),
    StructField("revision", StructType([
        StructField("text", StringType())
    ]))
])

# One row per text file

df = spark.read.parquet(os.path.join(INPUT_FILES_PATH, "aircraft_articles/"))


METRIC_PARAMETER_FIELDS = {
    "maximum_speed_kph": ("Maximum Speed", r"^\s*([\d,]+(?:\.\d+)?)\s*kph\b"),
    "service_ceiling_m": ("Service Ceiling", r"^\s*([\d,]+(?:\.\d+)?)\s*m\b"),
    "operational_range_km": ("Operational Range", r"^\s*([\d,]+(?:\.\d+)?)\s*km\b"),
    "rate_of_climb_m_per_min": ("Rate-of-Climb", r"^\s*([\d,]+(?:\.\d+)?)\s*m\s*/\s*min\b"),
    "length_m": ("Length", r"^\s*([\d,]+(?:\.\d+)?)\s*m\b"),
    "width_m": ("Width", r"^\s*([\d,]+(?:\.\d+)?)\s*m\b"),
    "height_m": ("Height", r"^\s*([\d,]+(?:\.\d+)?)\s*m\b"),
    "empty_weight_kg": ("Empty Weight", r"^\s*([\d,]+(?:\.\d+)?)\s*kg\b"),
    "mtow_kg": ("MTOW", r"^\s*([\d,]+(?:\.\d+)?)\s*kg\b"),
    "cruise_speed_kph": ("Cruise Speed", r"^\s*([\d,]+(?:\.\d+)?)\s*kph\b")
}

# extract infobox, categories etc.
wiki_extracted_df = df.select("title", "text",
    F.regexp_extract("text", REGEX_PATTERNS["INFOBOX"], 1).alias("infobox"),
    F.regexp_extract("text", REGEX_PATTERNS["VARIANTS_SECTION"], 1).alias("variants_raw"),
    F.regexp_extract("text", REGEX_PATTERNS["CATEGORIES"],1).alias("categories"),
    F.regexp_extract("text", REGEX_PATTERNS["SPECS"], 1).alias("specs_box"),
    F.regexp_extract("text", REGEX_PATTERNS["FIRST_SECTION"], 1).alias("first_section")
)
# Keep box line breaks and nested markup intact until field extraction. The
# field regex is anchored to each parameter line, so cleaning newlines here
# would merge all parameters into the first field's value.

wiki_extracted_df = wiki_extracted_df.select("title", "text", "categories",
    "infobox",
    F.regexp_replace(F.regexp_replace("variants_raw", REGEX_PATTERNS["WIKI_FILE"], ""), REGEX_PATTERNS["CLEANING_GENERAL"], "").alias("variants_raw"),
    "specs_box",
    F.regexp_replace(F.regexp_replace("first_section", REGEX_PATTERNS["WIKI_FILE"], ""), REGEX_PATTERNS["CLEANING_GENERAL"], "").alias("first_section")
    

)

print("Before")
print(wiki_extracted_df.count())

wiki_extracted_df = wiki_extracted_df.filter(
    F.regexp_count(
        F.col("infobox"),
        F.lit(REGEX_PATTERNS["MIL_AIRCRAFT"])
    ) > 0
)

wiki_extracted_df = wiki_extracted_df.filter(
    F.regexp_count(F.col("infobox"), F.lit(r"\|")) > 0
)
print("After")

print(wiki_extracted_df.count())

# final extraction
def extract_field_map(column):
    keys = F.regexp_extract_all(
        column, F.lit(REGEX_PATTERNS["INFOBOX_FIELDS"]), 1
    )
    values = F.regexp_extract_all(
        column, F.lit(REGEX_PATTERNS["INFOBOX_FIELDS"]), 2
    )
    cleaned_values = F.transform(
        values,
        lambda value: F.regexp_replace(
            F.regexp_replace(value, REGEX_PATTERNS["WIKI_FILE"], ""),
            REGEX_PATTERNS["CLEANING_GENERAL"],
            "",
        ),
    )
    return F.map_from_arrays(keys, cleaned_values)


wiki_extracted_df  = wiki_extracted_df.select("title", "categories", "first_section",
    F.map_from_arrays(
        F.regexp_extract_all("variants_raw", F.lit(REGEX_PATTERNS["VARIANT"]), 1),
        F.regexp_extract_all("variants_raw", F.lit(REGEX_PATTERNS["VARIANT"]), 2)
    ).alias("variants"),
    extract_field_map(F.col("infobox")).alias("info"),
    extract_field_map(F.col("specs_box")).alias("specs")
)


spark.conf.set("spark.sql.caseSensitive", "true")
original_site_schema = StructType([ 
    StructField("title", StringType()),
    StructField("year", StringType()),
    StructField("country", StringType()),
    StructField("content_clear", StringType()),
    StructField("armament", StringType()),
    StructField("propulsion", StringType()),
    StructField("role", ArrayType(StringType())),
    StructField("variants", ArrayType(StringType())),
    StructField("paramaters", StructType([
        StructField("Maximum Speed", StringType()),
        StructField("Service Ceiling", StringType()),
        StructField("Operational Range", StringType()),
        StructField("Rate-of-Climb", StringType()),
        StructField("Length", StringType()),
        StructField("Width", StringType()),
        StructField("Height", StringType()),
        StructField("Empty Weight", StringType()),
        StructField("MTOW", StringType()),
        StructField("Cruise Speed", StringType())
    ]))


])

def normalize_key(col):
    return F.regexp_replace(
        F.trim(F.regexp_replace(F.trim(F.lower(col)), r"\(.+?\)", "")), 
    r"\s+|/", "-")
    

original_site_df = spark.read.schema(original_site_schema).parquet(os.path.join(INPUT_FILES_PATH, "aircraft_articles_original_site/"))
original_site_df = original_site_df.drop_duplicates(["title"])

original_site_df = original_site_df.withColumn("title_key", normalize_key(F.col("title")))

original_site_df = original_site_df.filter(F.col("content_clear") != "")

for field_name, (parameter_name, metric_pattern) in METRIC_PARAMETER_FIELDS.items():
    metric_value = F.regexp_extract(
        F.col("paramaters").getField(parameter_name),
        metric_pattern,
        1
    )
    original_site_df = original_site_df.withColumn(
        field_name,
        F.regexp_replace(metric_value, ",", "").cast("double")
    )


info = F.col("info")
specs = F.col("specs")


wiki_extracted_df = wiki_extracted_df.select(
    F.col("title").alias("title"),
    "categories",
    "variants",
    F.regexp_extract(
        F.concat_ws(" ", info["introduction"], info["first_flight"]),
        r"\b(\d{4})\b", 1,
    ).alias("year"),
    info["national_origin"].alias("country"),
    F.col("first_section").alias("first_section"),
    F.concat_ws("; ", *[
        specs[key] for key in [
            "armament", "guns", "bombs", "missiles", "rockets",
            "hardpoints", "hardpoint capacity", "hardpoint bombs",
            "hardpoint missiles", "hardpoint rockets", "hardpoint other",
        ]
    ]).alias("armament"),
    F.concat_ws("; ", *[
        specs[f"eng{i} name"] for i in range(1, 4)
    ]).alias("propulsion"),
    specs["max speed kmh"].alias("maximum_speed_kph"),
    specs["ceiling m"].alias("service_ceiling_m"),
    specs["range km"].alias("operational_range_km"),
    specs["climb rate ms"].alias("rate_of_climb_m_per_min"),
    specs["length m"].alias("length_m"),
    specs["width m"].alias("width_m"),
    specs["height m"].alias("height_m"),
    specs["empty weight kg"].alias("empty_weight_kg"),
    specs["max takeoff weight kg"].alias("mtow_kg"),
    specs["cruise speed kmh"].alias("cruise_speed_kph"),
)


for field_name in METRIC_PARAMETER_FIELDS:
    wiki_extracted_df = wiki_extracted_df.withColumn(
        field_name,
        F.expr(
            f"try_cast(regexp_replace(`{field_name}`, ',', '') AS DOUBLE)"
        ),
    )

wiki_extracted_df = wiki_extracted_df.withColumn(
    "rate_of_climb_m_per_min",
    F.col("rate_of_climb_m_per_min") * 60,
)
wiki_extracted_df = wiki_extracted_df.withColumn("title_key", normalize_key(F.col("title")))


wiki_extracted_df.show(n=20)




merged_df = (
    original_site_df.alias("original")
    .join(
        wiki_extracted_df.alias("wiki"),
        original_site_df["title_key"] == wiki_extracted_df["title_key"],
        how="full_outer",
    )
    .select(
        F.coalesce(
            F.col("original.title"), F.col("wiki.title")
        ).alias("title"),
        F.coalesce(
            F.col("original.year"), F.col("wiki.year")
        ).alias("year"),
        F.coalesce(
            F.col("original.country"), F.col("wiki.country")
        ).alias("country"),
        F.coalesce(
            F.col("original.content_clear"), F.col("wiki.first_section")
        ).alias("content_clear"),
        F.coalesce(
            F.col("original.armament"), F.col("wiki.armament")
        ).alias("armament"),
        F.coalesce(
            F.col("original.propulsion"), F.col("wiki.propulsion")
        ).alias("propulsion"),
        *[
            F.coalesce(
                F.col(f"original.{field_name}"),
                F.col(f"wiki.{field_name}"),
            ).alias(field_name)
            for field_name in METRIC_PARAMETER_FIELDS
        ],
        F.col("wiki.title").alias("wiki_title"),


        F.coalesce(
            F.when(
                F.size(F.col("original.role")) > 0,
                F.concat_ws("; ", F.col("original.role")),
            ),
            F.col("wiki.categories"),
        ).alias("categories"),
        F.coalesce(
            F.col("original.variants"),
            F.transform(
                F.map_entries(F.col("wiki.variants")),
                lambda entry: F.concat_ws(
                    " - ", entry["key"], entry["value"]
                ),
            ),
        ).alias("variants"),
        F.coalesce(
            F.col("original.title_key"), F.col("wiki.title_key")
        ).alias("title_key"),
    )
)


merged_df_inner = (
    original_site_df.alias("original")
    .join(
        wiki_extracted_df.alias("wiki"),
        original_site_df["title_key"] == wiki_extracted_df["title_key"],
        how="inner",
    )
    .select(
        F.coalesce(
            F.col("original.title"), F.col("wiki.title")
        ).alias("title"),
        F.coalesce(
            F.col("original.year"), F.col("wiki.year")
        ).alias("year"),
        F.coalesce(
            F.col("original.country"), F.col("wiki.country")
        ).alias("country"),
        F.coalesce(
            F.col("original.content_clear"), F.col("wiki.first_section")
        ).alias("content_clear"),
        F.coalesce(
            F.col("original.armament"), F.col("wiki.armament")
        ).alias("armament"),
        F.coalesce(
            F.col("original.propulsion"), F.col("wiki.propulsion")
        ).alias("propulsion"),
        *[
            F.coalesce(
                F.col(f"original.{field_name}"),
                F.col(f"wiki.{field_name}"),
            ).alias(field_name)
            for field_name in METRIC_PARAMETER_FIELDS
        ],
        F.col("wiki.title").alias("wiki_title"),


        F.coalesce(
            F.when(
                F.size(F.col("original.role")) > 0,
                F.concat_ws("; ", F.col("original.role")),
            ),
            F.col("wiki.categories"),
        ).alias("categories"),
        F.coalesce(
            F.col("original.variants"),
            F.transform(
                F.map_entries(F.col("wiki.variants")),
                lambda entry: F.concat_ws(
                    " - ", entry["key"], entry["value"]
                ),
            ),
        ).alias("variants"),
        F.coalesce(
            F.col("original.title_key"), F.col("wiki.title_key")
        ).alias("title_key"),
    )
)

print(original_site_df.count())
print(merged_df.count())
print(merged_df_inner.count())


#merged_df_inner.printSchema()

#merged_df_inner.select(*METRIC_PARAMETER_FIELDS.keys()).show(truncate=True, n=10)

merged_df.write.mode("overwrite").json(
    OUTPUT_FILES_PATH + "aircraft_articles_after_join"
)



