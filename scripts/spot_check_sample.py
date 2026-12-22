import sqlite3
import random
import json

con = sqlite3.connect('data/db/archicraft.sqlite')
cur = con.cursor()

# Seeded random sample of 10 rules across distinct authorities and categories
random.seed(42)
all_rules = cur.execute("""
    SELECT rule_id, authority, category, parameter, value, value_unit, clause, pdf_page, document, source_file, quote, status
    FROM rules
""").fetchall()

# Sample 10 across different authorities
sampled_rules = []
authorities = list(set(r[1] for r in all_rules))
random.shuffle(authorities)

used_rules = set()
for auth in authorities:
    auth_rules = [r for r in all_rules if r[1] == auth and r[0] not in used_rules]
    if auth_rules:
        pick = random.choice(auth_rules)
        sampled_rules.append(pick)
        used_rules.add(pick[0])
    if len(sampled_rules) >= 10:
        break

# If less than 10, fill from remaining
if len(sampled_rules) < 10:
    rem = [r for r in all_rules if r[0] not in used_rules]
    random.shuffle(rem)
    sampled_rules.extend(rem[:10 - len(sampled_rules)])

print("=== SEEDED SAMPLE OF 10 RULES ===")
for r in sampled_rules:
    print(f"Rule ID: {r[0]} | Auth: {r[1]} | Cat: {r[2]} | Param: {r[3]} = {r[4]} {r[5]}")
    print(f"  Clause: {r[6]} | Page: {r[7]} | Document: {r[8]}")
    print(f"  Quote: {r[10][:120]}...")
    print(f"  Status: {r[11]}\n")

# Seeded sample of 10 costs
all_costs = cur.execute("""
    SELECT cost_id, city, category, item_en, quality_tier, rate_pkr, unit, rate_date, source_url, status
    FROM costs
""").fetchall()

random.seed(42)
random.shuffle(all_costs)
sampled_costs = all_costs[:10]

print("\n=== SEEDED SAMPLE OF 10 COSTS ===")
for c in sampled_costs:
    print(f"Cost ID: {c[0]} | City: {c[1]} | Item: {c[3]} ({c[4]}) | Rate: {c[5]} PKR/{c[6]}")
    print(f"  Rate Date: {c[7]} | Source URL: {c[8]}")
    print(f"  Status: source not checked\n")
