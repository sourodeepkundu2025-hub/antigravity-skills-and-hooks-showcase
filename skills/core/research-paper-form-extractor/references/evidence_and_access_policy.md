# Evidence and legal-access policy

## Evidence lanes

1. `pdf_full_text`: locally present, `%PDF-` signature valid, parseable, title/DOI matched, SHA-256 recorded.
2. `xml_or_html_full_text`: publisher or repository full text is legally accessible, but original PDF is unavailable; page-layout claims are prohibited.
3. `metadata_only`: title/identifier/abstract or ledger metadata only; no full-text writing or layout claims.

Never collapse these lanes.

## Permitted acquisition routes

- Publisher open-access PDF.
- PubMed Central or Europe PMC open-access PDF/XML.
- arXiv or another recognized preprint server.
- Institutional repository accepted manuscript when license/access terms allow it.
- Author-hosted manuscript with clear public access.
- Official proceedings repository.

## Prohibited routes

- Credential sharing, paywall bypass, session theft, CAPTCHA circumvention, robots bypass, or access-control evasion.
- “Request PDF” or social-network pages that require an account unless the user completes access personally and supplies the file.
- Reconstructing an unavailable article from snippets and calling it full text.
- Downloading a same-topic paper as a substitute for the identified paper.

## Identity gate

For every candidate, compare stable paper ID, normalized title, DOI/identifier, venue/year, and first-page authors. A mismatch is quarantined. A correct filename is not proof of identity.

## Citation and copyright

Summarize structure and findings. Avoid long verbatim extraction. Keep short locators and source-file hashes so a researcher can inspect the original.
