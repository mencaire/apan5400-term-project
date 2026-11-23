"""NYC Stay Lens: data pipeline and web app for 30+ night renters in NYC.

Package layout follows the pipeline stages (see docs/architecture.md):

    config      paths, analysis window, connection settings
    extract     get raw files into data/raw (immutable)
    transform   Spark jobs: raw -> curated (silver) -> gold
    quality     data quality checks shared by every stage
    load        write gold data to MongoDB and run metadata to PostgreSQL
    api         FastAPI REST API (serves the built web/ page too)

The notebooks in notebooks/ run these stages in order and explain each step.
"""

__version__ = "0.1.0"
