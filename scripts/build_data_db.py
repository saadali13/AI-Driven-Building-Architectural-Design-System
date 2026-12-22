"""
Unified SQLite Database Builder for ArchiCraft AI.
Compiles all data assets into data/db/archicraft.sqlite with FTS5 search.

Idempotent: Uses hash tracking in `_build_metadata` to rebuild only when source files change.
"""

import hashlib
import json
import os
import sqlite3
import sys
from pathlib import Path
from typing import Any, Dict, List

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
DB_DIR = DATA_DIR / "db"
DB_PATH = DB_DIR / "archicraft.sqlite"


def compute_file_hash(filepath: Path) -> str:
    """Computes SHA256 of a file."""
    h = hashlib.sha256()
    with open(filepath, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def init_db(con: sqlite3.Connection):
    """Initializes schema and tables."""
    cur = con.cursor()

    # Metadata table for idempotency
    cur.execute("""
        CREATE TABLE IF NOT EXISTS _build_metadata (
            key TEXT PRIMARY KEY,
            value TEXT
        );
    """)

    # 1. Rules table
    cur.execute("""
        CREATE TABLE IF NOT EXISTS rules (
            rule_id TEXT PRIMARY KEY,
            authority TEXT,
            scheme TEXT,
            plot_size_min_marla REAL,
            plot_size_max_marla REAL,
            plot_size_exact_marla REAL,
            category TEXT,
            parameter TEXT,
            value REAL,
            value_text TEXT,
            value_unit TEXT,
            condition TEXT,
            clause TEXT,
            pdf_page INTEGER,
            document TEXT,
            source_file TEXT,
            quote TEXT,
            status TEXT,
            marla_sqft REAL,
            raw_json TEXT
        );
    """)
    cur.execute("CREATE INDEX IF NOT EXISTS idx_rules_auth_param ON rules(authority, parameter);")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_rules_auth_marla ON rules(authority, plot_size_min_marla, plot_size_max_marla);")

    # Rules FTS5
    cur.execute("""
        CREATE VIRTUAL TABLE IF NOT EXISTS rules_fts USING fts5(
            rule_id UNINDEXED,
            authority,
            category,
            parameter,
            clause,
            quote,
            document,
            tokenize='porter unicode61'
        );
    """)

    # 2. Room Norms table (Empirical typical sizes, not statutory minimums)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS room_norms (
            norm_id TEXT PRIMARY KEY,
            room_type TEXT,
            min_area_sqft REAL,
            max_area_sqft REAL,
            typical_w_ft REAL,
            typical_l_ft REAL,
            min_dim_ft REAL,
            aspect_ratio REAL,
            trust_status TEXT,
            raw_json TEXT
        );
    """)

    # 3. Construction Costs table
    cur.execute("""
        CREATE TABLE IF NOT EXISTS costs (
            cost_id TEXT PRIMARY KEY,
            city TEXT,
            category TEXT,
            item_en TEXT,
            item_ur TEXT,
            quality_tier TEXT,
            rate_pkr REAL,
            unit TEXT,
            rate_date TEXT,
            source_doc TEXT,
            source_url TEXT,
            status TEXT,
            raw_json TEXT
        );
    """)
    cur.execute("CREATE INDEX IF NOT EXISTS idx_costs_city_tier ON costs(city, category, quality_tier);")

    # Costs FTS5
    cur.execute("""
        CREATE VIRTUAL TABLE IF NOT EXISTS costs_fts USING fts5(
            cost_id UNINDEXED,
            city,
            category,
            item_en,
            source_doc,
            tokenize='porter unicode61'
        );
    """)

    # 4. Quantity Factors (BOQ)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS quantity_factors (
            factor_id TEXT PRIMARY KEY,
            category TEXT,
            item_en TEXT,
            formula TEXT,
            coefficient REAL,
            unit TEXT,
            status TEXT,
            source TEXT,
            raw_json TEXT
        );
    """)

    # 5. Climate table
    cur.execute("""
        CREATE TABLE IF NOT EXISTS climate (
            zone_id TEXT PRIMARY KEY,
            zone_name TEXT,
            cities TEXT,
            summer_max_c REAL,
            winter_min_c REAL,
            annual_rainfall_mm REAL,
            insulation_roof TEXT,
            raw_json TEXT
        );
    """)

    # 6. Building Standards
    cur.execute("""
        CREATE TABLE IF NOT EXISTS standards (
            std_id TEXT PRIMARY KEY,
            domain TEXT,
            code TEXT,
            parameter TEXT,
            applies_to TEXT,
            value REAL,
            unit TEXT,
            notes TEXT,
            status TEXT,
            raw_json TEXT
        );
    """)

    # 7. Seismic Zones (BCP-2007)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS seismic_zones (
            loc_id TEXT PRIMARY KEY,
            tehsil TEXT,
            seismic_zone TEXT,
            pga_range TEXT,
            status TEXT,
            source_doc TEXT,
            pdf_page INTEGER,
            raw_json TEXT
        );
    """)
    cur.execute("CREATE INDEX IF NOT EXISTS idx_seismic_tehsil ON seismic_zones(tehsil);")

    # 8. Facade Styles
    cur.execute("""
        CREATE TABLE IF NOT EXISTS facades (
            preset_id TEXT PRIMARY KEY,
            style_name TEXT,
            description TEXT,
            tags TEXT,
            colors_json TEXT,
            raw_json TEXT
        );
    """)

    # 9. Reference Plans (Third-party empirical reference, strictly tagged)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS reference_plans (
            card_id TEXT PRIMARY KEY,
            plan_id TEXT,
            house_id TEXT,
            floor TEXT,
            plot_marla REAL,
            width_ft REAL,
            length_ft REAL,
            trust_status TEXT,
            raw_json TEXT
        );
    """)

    # 10. Source Document Text Corpus FTS5 (for full-text search across official PDFs)
    cur.execute("""
        CREATE VIRTUAL TABLE IF NOT EXISTS source_docs_fts USING fts5(
            doc_name,
            pdf_page UNINDEXED,
            text,
            tokenize='porter unicode61'
        );
    """)

    # 11. Regulation Clauses (d2_regulations)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS regulation_clauses (
            clause_id TEXT PRIMARY KEY,
            authority TEXT,
            city TEXT,
            doc_id TEXT,
            document TEXT,
            version_year TEXT,
            in_force TEXT,
            section TEXT,
            section_title TEXT,
            pdf_pages TEXT,
            topics TEXT,
            text TEXT,
            citation_type TEXT,
            status TEXT,
            raw_json TEXT
        );
    """)
    cur.execute("CREATE INDEX IF NOT EXISTS idx_reg_clauses_auth ON regulation_clauses(authority);")

    # 12. Code Clauses (d3_standards)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS code_clauses (
            code_id TEXT PRIMARY KEY,
            authority TEXT,
            city TEXT,
            doc_id TEXT,
            document TEXT,
            version_year TEXT,
            in_force TEXT,
            section TEXT,
            section_title TEXT,
            pdf_pages TEXT,
            topics TEXT,
            text TEXT,
            citation_type TEXT,
            status TEXT,
            raw_json TEXT
        );
    """)
    cur.execute("CREATE INDEX IF NOT EXISTS idx_code_clauses_auth ON code_clauses(authority);")

    # 13. Materials Spec (d7_materials)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS materials_spec (
            mat_id TEXT PRIMARY KEY,
            category TEXT,
            name_en TEXT,
            name_urdu TEXT,
            typical_use TEXT,
            grade_or_spec TEXT,
            unit_of_measure TEXT,
            region_note TEXT,
            status TEXT,
            raw_json TEXT
        );
    """)

    # 14. Textures (d9_textures)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS textures (
            texture_id TEXT PRIMARY KEY,
            name TEXT,
            category TEXT,
            subcategory TEXT,
            source_url TEXT,
            tileable INTEGER,
            tags TEXT,
            status TEXT,
            raw_json TEXT
        );
    """)

    # 15. Misc Guidelines & Terminology (d12_misc)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS misc_guidelines (
            misc_id TEXT PRIMARY KEY,
            category TEXT,
            term_en TEXT,
            term_urdu TEXT,
            definition_en TEXT,
            definition_ur TEXT,
            example TEXT,
            status TEXT,
            raw_json TEXT
        );
    """)

    # 16. Secondary Cities Fallback (data/fallback)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS secondary_cities (
            city_id TEXT PRIMARY KEY,
            title TEXT,
            text TEXT,
            authority TEXT,
            city TEXT,
            topic TEXT,
            source_title TEXT,
            source_quality TEXT,
            raw_json TEXT
        );
    """)

    # 17. BOQ Materials Specification (d5_boq)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS boq_materials (
            mat_id TEXT PRIMARY KEY,
            category TEXT,
            name_en TEXT,
            name_urdu TEXT,
            typical_use TEXT,
            grade_or_spec TEXT,
            unit_of_measure TEXT,
            status TEXT,
            raw_json TEXT
        );
    """)

    # 18. Pakistani English Lexicon (d10_pk_english)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS pk_lexicon (
            term TEXT PRIMARY KEY,
            expansion TEXT
        );
    """)

    # 19. CAD Plans (data/plans)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS cad_plans (
            plan_id TEXT PRIMARY KEY,
            house_id TEXT,
            floor TEXT,
            width_ft REAL,
            length_ft REAL,
            rooms_count INTEGER,
            status TEXT,
            raw_json TEXT
        );
    """)

    con.commit()


def populate_db(con: sqlite3.Connection) -> Dict[str, int]:
    """Reads all complete JSONL datasets and populates the database."""
    cur = con.cursor()
    counts = {}

    # 1. Rules
    rules_file = DATA_DIR / "rules" / "rules_table.jsonl"
    r_count = 0
    if rules_file.exists():
        cur.execute("DELETE FROM rules;")
        cur.execute("DELETE FROM rules_fts;")
        with open(rules_file, "r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                r = json.loads(line)
                rid = r.get("rule_id")
                auth = r.get("authority")
                scheme = r.get("scheme")
                pmin = r.get("plot_size_min_marla")
                pmax = r.get("plot_size_max_marla")
                pexact = r.get("plot_size_exact_marla")
                cat = r.get("category")
                param = r.get("parameter")
                val = r.get("value")
                val_text = r.get("value_text")
                val_unit = r.get("value_unit")
                cond = json.dumps(r.get("condition")) if r.get("condition") else None
                clause = r.get("clause")
                page = r.get("pdf_page")
                doc = r.get("document")
                src = r.get("source_file")
                quote = r.get("quote", "")
                status = r.get("status")
                marla_sqft = r.get("marla_sqft")
                raw = json.dumps(r)

                cur.execute("""
                    INSERT INTO rules (rule_id, authority, scheme, plot_size_min_marla, plot_size_max_marla,
                                       plot_size_exact_marla, category, parameter, value, value_text, value_unit,
                                       condition, clause, pdf_page, document, source_file, quote, status, marla_sqft, raw_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """, (rid, auth, scheme, pmin, pmax, pexact, cat, param, val, val_text, val_unit,
                      cond, clause, page, doc, src, quote, status, marla_sqft, raw))

                cur.execute("""
                    INSERT INTO rules_fts (rule_id, authority, category, parameter, clause, quote, document)
                    VALUES (?, ?, ?, ?, ?, ?, ?);
                """, (rid, auth, cat, param, str(clause or ""), quote, doc))
                r_count += 1
    counts["rules"] = r_count

    # 2. Room Norms
    norms_file = DATA_DIR / "d6_guidelines" / "room_norms.jsonl"
    rn_count = 0
    if norms_file.exists():
        cur.execute("DELETE FROM room_norms;")
        with open(norms_file, "r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                n = json.loads(line)
                cur.execute("""
                    INSERT INTO room_norms (norm_id, room_type, min_area_sqft, max_area_sqft,
                                            typical_w_ft, typical_l_ft, min_dim_ft, aspect_ratio, trust_status, raw_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """, (
                    n.get("norm_id"),
                    n.get("room_type"),
                    n.get("min_area_sqft"),
                    n.get("max_area_sqft"),
                    n.get("typical_w_ft"),
                    n.get("typical_l_ft"),
                    n.get("min_dim_ft"),
                    n.get("aspect_ratio"),
                    "typical (unverified)",
                    json.dumps(n)
                ))
                rn_count += 1
    counts["room_norms"] = rn_count

    # 3. Costs
    costs_file = DATA_DIR / "d4_costs" / "costs.jsonl"
    c_count = 0
    if costs_file.exists():
        cur.execute("DELETE FROM costs;")
        cur.execute("DELETE FROM costs_fts;")
        with open(costs_file, "r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                c = json.loads(line)
                src_obj = c.get("source") or {}
                src_doc = src_obj.get("document") if isinstance(src_obj, dict) else str(src_obj)
                src_url = src_obj.get("url") if isinstance(src_obj, dict) else c.get("source_url")
                cid = c.get("cost_id")
                city = c.get("city")
                cat = c.get("category")
                item_en = c.get("item_en") or c.get("item")
                item_ur = c.get("item_ur")
                tier = c.get("quality_tier")
                rate = c.get("rate_pkr")
                unit = c.get("unit")
                rate_dt = c.get("rate_date")
                status = "source_not_checked"  # Explicitly enforce user instruction: URLs exist but unvisited

                cur.execute("""
                    INSERT INTO costs (cost_id, city, category, item_en, item_ur, quality_tier,
                                       rate_pkr, unit, rate_date, source_doc, source_url, status, raw_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """, (cid, city, cat, item_en, item_ur, tier, rate, unit, rate_dt, src_doc, src_url, status, json.dumps(c)))

                cur.execute("""
                    INSERT INTO costs_fts (cost_id, city, category, item_en, source_doc)
                    VALUES (?, ?, ?, ?, ?);
                """, (cid, city, cat, item_en or "", src_doc or ""))
                c_count += 1
    counts["costs"] = c_count

    # 4. Quantity Factors
    qf_file = DATA_DIR / "d5_boq" / "quantity_factors.jsonl"
    qf_count = 0
    if qf_file.exists():
        cur.execute("DELETE FROM quantity_factors;")
        with open(qf_file, "r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                q = json.loads(line)
                cur.execute("""
                    INSERT INTO quantity_factors (factor_id, category, item_en, formula,
                                                  coefficient, unit, status, source, raw_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
                """, (
                    q.get("factor_id"),
                    q.get("category"),
                    q.get("item_en"),
                    q.get("formula"),
                    q.get("coefficient"),
                    q.get("unit"),
                    q.get("status"),
                    str(q.get("source")),
                    json.dumps(q)
                ))
                qf_count += 1
    counts["quantity_factors"] = qf_count

    # 5. Climate
    clim_file = DATA_DIR / "d5_climate" / "climate.jsonl"
    clim_count = 0
    if clim_file.exists():
        cur.execute("DELETE FROM climate;")
        with open(clim_file, "r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                cl = json.loads(line)
                cur.execute("""
                    INSERT INTO climate (zone_id, zone_name, cities, summer_max_c,
                                         winter_min_c, annual_rainfall_mm, insulation_roof, raw_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?);
                """, (
                    cl.get("zone_id"),
                    cl.get("zone_name"),
                    json.dumps(cl.get("cities", [])),
                    cl.get("summer_max_c"),
                    cl.get("winter_min_c"),
                    cl.get("annual_rainfall_mm"),
                    cl.get("insulation_roof"),
                    json.dumps(cl)
                ))
                clim_count += 1
    counts["climate"] = clim_count

    # 6. Standards
    std_file = DATA_DIR / "d3_standards" / "standards.jsonl"
    std_count = 0
    if std_file.exists():
        cur.execute("DELETE FROM standards;")
        with open(std_file, "r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                s = json.loads(line)
                cur.execute("""
                    INSERT INTO standards (std_id, domain, code, parameter, applies_to,
                                           value, unit, notes, status, raw_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """, (
                    s.get("std_id"),
                    s.get("domain"),
                    s.get("code"),
                    s.get("parameter"),
                    s.get("applies_to"),
                    s.get("value"),
                    s.get("unit"),
                    s.get("notes"),
                    s.get("status"),
                    json.dumps(s)
                ))
                std_count += 1
    counts["standards"] = std_count

    # 7. Seismic Zones
    sz_file = DATA_DIR / "d3_standards" / "seismic_zones.jsonl"
    sz_count = 0
    if sz_file.exists():
        cur.execute("DELETE FROM seismic_zones;")
        with open(sz_file, "r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                sz = json.loads(line)
                src = sz.get("source") or {}
                cur.execute("""
                    INSERT INTO seismic_zones (loc_id, tehsil, seismic_zone, pga_range,
                                               status, source_doc, pdf_page, raw_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?);
                """, (
                    sz.get("id"),
                    sz.get("tehsil"),
                    sz.get("seismic_zone"),
                    sz.get("peak_ground_acceleration"),
                    sz.get("status"),
                    src.get("document"),
                    src.get("pdf_page"),
                    json.dumps(sz)
                ))
                sz_count += 1
    counts["seismic_zones"] = sz_count

    # 8. Facades
    fac_file = DATA_DIR / "d8_facades" / "facade_presets.jsonl"
    fac_count = 0
    if fac_file.exists():
        cur.execute("DELETE FROM facades;")
        with open(fac_file, "r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                fc = json.loads(line)
                cur.execute("""
                    INSERT INTO facades (preset_id, style_name, description, tags, colors_json, raw_json)
                    VALUES (?, ?, ?, ?, ?, ?);
                """, (
                    fc.get("preset_id"),
                    fc.get("style_name"),
                    fc.get("description"),
                    json.dumps(fc.get("tags", [])),
                    json.dumps(fc.get("render_colors", {})),
                    json.dumps(fc)
                ))
                fac_count += 1
    counts["facades"] = fac_count

    # 9. Reference Plans
    pc_file = DATA_DIR / "plan_cards" / "plan_cards.jsonl"
    pc_count = 0
    if pc_file.exists():
        cur.execute("DELETE FROM reference_plans;")
        with open(pc_file, "r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                pc = json.loads(line)
                cur.execute("""
                    INSERT INTO reference_plans (card_id, plan_id, house_id, floor,
                                                 plot_marla, width_ft, length_ft, trust_status, raw_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
                """, (
                    pc.get("card_id"),
                    pc.get("plan_id"),
                    pc.get("house_id"),
                    pc.get("floor"),
                    pc.get("plot_marla"),
                    pc.get("plot_width_ft"),
                    pc.get("plot_length_ft"),
                    "reference example (unverified, third-party source)",
                    json.dumps(pc)
                ))
                pc_count += 1
    counts["reference_plans"] = pc_count

    # 10. Source Docs FTS5
    src_text_dir = DATA_DIR / "source_docs" / "_text"
    txt_count = 0
    if src_text_dir.exists():
        cur.execute("DELETE FROM source_docs_fts;")
        for tfile in sorted(src_text_dir.glob("*.jsonl")):
            doc_name = tfile.stem
            with open(tfile, "r", encoding="utf-8") as f:
                for line in f:
                    if not line.strip():
                        continue
                    pobj = json.loads(line)
                    cur.execute("""
                        INSERT INTO source_docs_fts (doc_name, pdf_page, text)
                        VALUES (?, ?, ?);
                    """, (doc_name, pobj.get("pdf_page"), pobj.get("text", "")))
                    txt_count += 1
    counts["source_docs_fts"] = txt_count

    # 11. Regulation Clauses (d2_regulations)
    reg_file = DATA_DIR / "d2_regulations" / "regulation_clauses.jsonl"
    reg_count = 0
    if reg_file.exists():
        cur.execute("DELETE FROM regulation_clauses;")
        with open(reg_file, "r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                rc = json.loads(line)
                cur.execute("""
                    INSERT INTO regulation_clauses (clause_id, authority, city, doc_id, document,
                                                   version_year, in_force, section, section_title,
                                                   pdf_pages, topics, text, citation_type, status, raw_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """, (
                    rc.get("id"),
                    rc.get("authority"),
                    rc.get("city"),
                    rc.get("doc_id"),
                    rc.get("document"),
                    rc.get("version_year"),
                    str(rc.get("in_force")),
                    rc.get("section"),
                    rc.get("section_title"),
                    json.dumps(rc.get("pdf_pages", [])),
                    json.dumps(rc.get("topics", [])),
                    rc.get("text"),
                    rc.get("citation_type"),
                    rc.get("status"),
                    json.dumps(rc)
                ))
                reg_count += 1
    counts["regulation_clauses"] = reg_count

    # 12. Code Clauses (d3_standards)
    code_file = DATA_DIR / "d3_standards" / "code_clauses.jsonl"
    code_count = 0
    if code_file.exists():
        cur.execute("DELETE FROM code_clauses;")
        with open(code_file, "r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                cc = json.loads(line)
                cur.execute("""
                    INSERT INTO code_clauses (code_id, authority, city, doc_id, document,
                                             version_year, in_force, section, section_title,
                                             pdf_pages, topics, text, citation_type, status, raw_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """, (
                    cc.get("id"),
                    cc.get("authority"),
                    cc.get("city"),
                    cc.get("doc_id"),
                    cc.get("document"),
                    cc.get("version_year"),
                    str(cc.get("in_force")),
                    cc.get("section"),
                    cc.get("section_title"),
                    json.dumps(cc.get("pdf_pages", [])),
                    json.dumps(cc.get("topics", [])),
                    cc.get("text"),
                    cc.get("citation_type"),
                    cc.get("status"),
                    json.dumps(cc)
                ))
                code_count += 1
    counts["code_clauses"] = code_count

    # 13. Materials Spec (d7_materials)
    mat_file = DATA_DIR / "d7_materials" / "materials.jsonl"
    mat_count = 0
    if mat_file.exists():
        cur.execute("DELETE FROM materials_spec;")
        with open(mat_file, "r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                m = json.loads(line)
                cur.execute("""
                    INSERT INTO materials_spec (mat_id, category, name_en, name_urdu, typical_use,
                                               grade_or_spec, unit_of_measure, region_note, status, raw_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """, (
                    m.get("mat_id"),
                    m.get("category"),
                    m.get("name_en"),
                    m.get("name_urdu"),
                    m.get("typical_use"),
                    m.get("grade_or_spec"),
                    m.get("unit_of_measure"),
                    m.get("region_note"),
                    m.get("status"),
                    json.dumps(m)
                ))
                mat_count += 1
    counts["materials_spec"] = mat_count

    # 14. Textures (d9_textures)
    tex_file = DATA_DIR / "d9_textures" / "textures.jsonl"
    tex_count = 0
    if tex_file.exists():
        cur.execute("DELETE FROM textures;")
        with open(tex_file, "r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                t = json.loads(line)
                cur.execute("""
                    INSERT INTO textures (texture_id, name, category, subcategory, source_url,
                                         tileable, tags, status, raw_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
                """, (
                    t.get("texture_id"),
                    t.get("name"),
                    t.get("category"),
                    t.get("subcategory"),
                    t.get("source_url"),
                    1 if t.get("tileable") else 0,
                    json.dumps(t.get("tags", [])),
                    t.get("status"),
                    json.dumps(t)
                ))
                tex_count += 1
    counts["textures"] = tex_count

    # 15. Misc Guidelines & Terminology (d12_misc)
    misc_file = DATA_DIR / "d12_misc" / "misc.jsonl"
    misc_count = 0
    if misc_file.exists():
        cur.execute("DELETE FROM misc_guidelines;")
        with open(misc_file, "r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                mg = json.loads(line)
                cur.execute("""
                    INSERT INTO misc_guidelines (misc_id, category, term_en, term_urdu, definition_en,
                                                definition_ur, example, status, raw_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
                """, (
                    mg.get("misc_id"),
                    mg.get("category"),
                    mg.get("term_en"),
                    mg.get("term_urdu"),
                    mg.get("definition_en"),
                    mg.get("definition_ur"),
                    mg.get("example"),
                    mg.get("status"),
                    json.dumps(mg)
                ))
                misc_count += 1
    counts["misc_guidelines"] = misc_count

    # 16. Secondary Cities Fallback (data/fallback)
    fallback_file = DATA_DIR / "fallback" / "secondary_cities.jsonl"
    fb_count = 0
    if fallback_file.exists():
        cur.execute("DELETE FROM secondary_cities;")
        with open(fallback_file, "r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                sc = json.loads(line)
                cur.execute("""
                    INSERT INTO secondary_cities (city_id, title, text, authority, city, topic,
                                                 source_title, source_quality, raw_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
                """, (
                    sc.get("id"),
                    sc.get("title"),
                    sc.get("text"),
                    sc.get("authority"),
                    sc.get("city"),
                    sc.get("topic"),
                    sc.get("source_title"),
                    sc.get("source_quality"),
                    json.dumps(sc)
                ))
                fb_count += 1
    counts["secondary_cities"] = fb_count

    # 17. BOQ Materials Specification (d5_boq)
    boq_mat_file = DATA_DIR / "d5_boq" / "materials.jsonl"
    bm_count = 0
    if boq_mat_file.exists():
        cur.execute("DELETE FROM boq_materials;")
        with open(boq_mat_file, "r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                bm = json.loads(line)
                cur.execute("""
                    INSERT INTO boq_materials (mat_id, category, name_en, name_urdu, typical_use,
                                              grade_or_spec, unit_of_measure, status, raw_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
                """, (
                    bm.get("mat_id"),
                    bm.get("category"),
                    bm.get("name_en"),
                    bm.get("name_urdu"),
                    bm.get("typical_use"),
                    bm.get("grade_or_spec"),
                    bm.get("unit_of_measure"),
                    bm.get("status"),
                    json.dumps(bm)
                ))
                bm_count += 1
    counts["boq_materials"] = bm_count

    # 18. Pakistani English Lexicon (d10_pk_english)
    lex_file = DATA_DIR / "d10_pk_english" / "lexicon.json"
    lex_count = 0
    if lex_file.exists():
        cur.execute("DELETE FROM pk_lexicon;")
        with open(lex_file, "r", encoding="utf-8") as f:
            lex_data = json.load(f)
            for k, v in lex_data.items():
                cur.execute("INSERT OR REPLACE INTO pk_lexicon (term, expansion) VALUES (?, ?);", (k, v))
                lex_count += 1
    counts["pk_lexicon"] = lex_count

    # 19. CAD Plans (data/plans)
    plans_dir = DATA_DIR / "plans"
    plan_count = 0
    if plans_dir.exists():
        cur.execute("DELETE FROM cad_plans;")
        for pf in sorted(plans_dir.glob("*.json")):
            with open(pf, "r", encoding="utf-8") as f:
                pdata = json.load(f)
                plot_info = pdata.get("plot", {})
                cur.execute("""
                    INSERT INTO cad_plans (plan_id, house_id, floor, width_ft, length_ft,
                                          rooms_count, status, raw_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?);
                """, (
                    pdata.get("plan_id", pf.stem),
                    pdata.get("house_id"),
                    pdata.get("floor"),
                    plot_info.get("width_ft"),
                    plot_info.get("length_ft"),
                    len(pdata.get("rooms", [])),
                    pdata.get("status"),
                    json.dumps(pdata)
                ))
                plan_count += 1
    counts["cad_plans"] = plan_count

    con.commit()
    return counts


def build(force: bool = False):
    """Executes build with hash checking."""
    DB_DIR.mkdir(parents=True, exist_ok=True)

    # Check manifest or hashes
    source_files = [
        DATA_DIR / "rules" / "rules_table.jsonl",
        DATA_DIR / "d6_guidelines" / "room_norms.jsonl",
        DATA_DIR / "d4_costs" / "costs.jsonl",
        DATA_DIR / "d5_boq" / "quantity_factors.jsonl",
        DATA_DIR / "d5_climate" / "climate.jsonl",
        DATA_DIR / "d3_standards" / "standards.jsonl",
        DATA_DIR / "d3_standards" / "seismic_zones.jsonl",
        DATA_DIR / "d8_facades" / "facade_presets.jsonl",
        DATA_DIR / "plan_cards" / "plan_cards.jsonl",
    ]
    source_files += sorted((DATA_DIR / "source_docs" / "_text").glob("*.jsonl"))

    combined_hash = hashlib.sha256()
    for sf in source_files:
        if sf.exists():
            combined_hash.update(compute_file_hash(sf).encode("utf-8"))
    build_fingerprint = combined_hash.hexdigest()

    con = sqlite3.connect(str(DB_PATH))
    init_db(con)

    cur = con.cursor()
    cur.execute("SELECT value FROM _build_metadata WHERE key = 'fingerprint';")
    row = cur.fetchone()

    if not force and row and row[0] == build_fingerprint:
        print(f"[SQLite Builder] Database {DB_PATH.name} is up to date (fingerprint: {build_fingerprint[:12]}).")
        con.close()
        return

    print(f"[SQLite Builder] Compiling dataset tables into {DB_PATH} ...")
    counts = populate_db(con)

    cur.execute("INSERT OR REPLACE INTO _build_metadata (key, value) VALUES ('fingerprint', ?);", (build_fingerprint,))
    con.commit()
    con.close()

    print(f"[SQLite Builder] Successfully built {DB_PATH.name}:")
    for tbl, count in counts.items():
        print(f"  - {tbl:<18}: {count:>6} records")


if __name__ == "__main__":
    force_build = "--force" in sys.argv
    build(force=force_build)
