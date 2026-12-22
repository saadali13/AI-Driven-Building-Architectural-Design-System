"""Server-side state for real users: accounts, persistent jobs, projects and their versions.

Everything lives under the instance folder (ARCHAI_INSTANCE_DIR, default <repo>/instance), never in output/ or data/.
Standard library only (sqlite3 + JSON files).
"""
