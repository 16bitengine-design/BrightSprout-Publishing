# BrightSprout Publishing

An automated production system for original children's coloring and activity books, with a matching solution edition for every title. Sales, printing, and distribution are handled offline.

## Product standards

- Standard trim: A5 (148 × 210 mm).
- Standard interior: 36 pages; covers are separate.
- Original edition: black-and-white line art and age-appropriate activities.
- Solution edition: page-for-page companion with suggested coloured examples and verified activity answers.
- Both editions share the same page numbering, trim size, and layout.
- Print-ready PDF output and repeatable quality checks are required.

## Commercial planning targets

These are planning targets, not confirmed printer quotations:

- Original edition retail target: UGX 8,000.
- Solution edition retail target: UGX 10,000.
- Bundle retail target: UGX 15,000.
- Printing-cost targets must be validated with local bulk-printer quotations before being treated as production limits.

## Quality comes before volume

A title is complete only when both editions pass content, artwork, matching, and PDF preflight checks. The system must not count incomplete or failed titles as finished. It should avoid duplicate concepts and illustrations, respect copyright and licensing, and keep a record of source/provenance for generated assets.

## Planned architecture

- `engine/`: topic planning, page composition, solution pairing, PDF export.
- `catalogue/`: topic pools and approved book plans.
- `templates/`: reusable page and cover layouts.
- `quality_control/`: validation and preflight checks.
- `production/`: manifests and job state.
- `completed_books/`: generated original and solution PDFs, plus metadata.

## Development status

This repository currently contains the project specification and initial automation foundation. The illustration-generation and PDF-production engines are planned implementation stages; no completed book should be claimed until real PDFs have been generated and validated.

## Run checks locally

```bash
python -m pip install -e ".[dev]"
pytest
python -m brightsprout validate-spec
```

## Privacy and credentials

Never commit API keys, passwords, access tokens, private customer data, or other secrets. Store any future credentials in GitHub Actions Secrets. Generated books and assets should be reviewed for licensing and child-safety requirements before release.
