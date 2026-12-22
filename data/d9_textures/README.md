# D9 — Texture List

Master-prompt designation: **D9**

30 CC0-licensed texture entries for Pakistani residential architecture 3D/2D
rendering. Download links and metadata only — **no images are shipped** in
this repository.

---

## Files

| File | Purpose |
|------|---------|
| `textures.jsonl` | 30 texture records (1 per line) |
| `schema.json` | JSON Schema for one record |
| `validate_d9.py` | Validator script |

---

## Record count: 30

Category breakdown:

| Category | Count |
|----------|-------|
| stone | 5 |
| metal | 4 |
| plaster | 4 |
| tile | 4 |
| roof | 3 |
| ground | 3 |
| concrete | 2 |
| masonry | 2 |
| wood | 2 |
| glass | 1 |

---

## License

All 30 textures are listed from sites that offer **CC0 1.0** (public domain)
downloads. The majority (28/30) are from [ambientcg.com](https://ambientcg.com)
and [polyhaven.com](https://polyhaven.com), which host only CC0 PBR textures.

**You must verify the license on the source page before downloading**, as
content on these sites may occasionally be updated or the license may change.

No texture files are included in this repository. The `source_url` fields
are download/detail page links only.

---

## Schema summary

```
texture_id    tx_NNN
name          descriptive name
category      enum (12 values)
subcategory   string
source_url    URI (download or detail page)
license       CC0 1.0 | CC-BY 3.0 | CC-BY 4.0 | Public Domain
source_site   enum (10 approved sites)
resolution    "1K" | "2K" | "4K"
tileable      boolean
pbr_maps      array: albedo | normal | roughness | metalness | ao | height | displacement
tags          array (min 2)
notes         string | null
status        verified | unverified | unavailable
```

`status: "unverified"` = URL and name are plausible but the exact page has not
been individually confirmed in this session. Check the URL before use.

---

## Approved source sites

Only textures from these CC0-only sites are included:
- **ambientcg.com** — primary source (CC0, PBR sets)
- **polyhaven.com** — CC0 PBR textures
- 3dtextures.me, freepbr.com, sharetextures.com, cgbookcase.com, texturecan.com,
  openverse.org, lostandtaken.com, arroway-textures.ch (secondary; check licence)

---

## Adding textures

1. Add record at bottom of `textures.jsonl`, next `tx_NNN` id.
2. Set `status: "unverified"` unless you have personally confirmed the page.
3. Only add from approved CC0 source sites.
4. Run `python data/d9_textures/validate_d9.py`.
5. Commit.
