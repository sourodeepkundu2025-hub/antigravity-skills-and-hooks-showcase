# Per-paper profile schema

Each corpus ID receives one profile with these sections:

1. Evidence status: lane, source file, hash, legal basis, integrity/retraction status, and explicit access boundary.
2. Scientific identity: task, prediction unit, dataset/cohort, subjects/samples, method, validation, metrics, and result summary.
3. Paper-form anatomy: page/word count, section sequence, sentence-density measures, rhetorical-move page locators, figures/tables, equations, and references.
4. Doctoral learning: problem framing, method reporting, evidence presentation, claim discipline, and transfer conditions.
5. Strong reusable patterns.
6. Risks and non-transferable features.

Required machine-readable fields include `paper_id`, `track`, `title`, `source_type`, `source_file`, `source_sha256`, `page_count`, `word_count_extracted`, `sections_detected`, `figure_caption_count`, `table_caption_count`, and `selected_visual_pages`.

For `metadata_only`, use zeros/blanks for unavailable full-text measures and state that prose/layout conclusions are prohibited.
