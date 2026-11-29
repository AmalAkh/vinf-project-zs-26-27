import os
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.indexing.idf_indexer import Indexer
if __name__ == "__main__":
    indexer = Indexer("/Users/amalakhmadinurov/Desktop/ZS_2026_2027/VINF/Project/data/spark_output/aircraft_articles_after_join", "data/index", multiline_json=True) 

    indexer.index()
