# Commercial release gate

BrightSprout review packages are **not** commercial releases. The automated pipeline can verify structured plans, PDF page geometry, asset presence/integrity, checksums and basic content red flags. It cannot certify literary merit, educational correctness, safeguarding suitability, originality, artistic quality or a printer's acceptance.

## Required before commercial release

1. Generate the complete book plan and every required page illustration.
2. Inspect the generated `editorial-quality-report.json` and `artwork-preflight-report.json`; resolve every blocker.
3. Complete qualified human reviews for editorial quality, educational accuracy, safeguarding, originality/rights and every final illustration.
4. Obtain the selected printer's written trim, bleed, spine, safe-area, binding, colour and PDF/export requirements. Never infer these values.
5. Produce final interior PDF(s) and a printer-approved full-wrap cover. The ordinary cover design proof and the full-wrap layout proof are not final print files.
6. Complete and sign `production/release-signoff.template.json` as a separate approval record. Set an approval to `true` only after that review actually occurred; identify the reviewer and date.
7. Supply the printer's real values in a copy of `production/printer-spec.template.json`.
8. Assemble the package:

```bash
brightsprout build-commercial-release \
  --plan path/to/final-plan.json \
  --interior-pdf path/to/printer-approved-interior.pdf \
  --full-wrap-pdf path/to/printer-approved-cover.pdf \
  --printer-spec path/to/printer-spec.json \
  --signoffs path/to/release-signoff.json \
  --output build/commercial-release
```

The command refuses release if approvals are missing, page counts or trim dimensions do not match, the cover dimensions do not match the printer profile, or the cover still identifies itself as a proof. It also requires a printer-tool PDF preflight report whose checksums match the supplied PDFs. The resulting ZIP contains the plan, final PDFs, printer specification, human approval record, PDF preflight evidence, checksums and a release manifest.

## Important boundaries

- A passing automated test suite is not a book approval.
- A generated image is not automatically visually approved.
- A rendered PDF is not automatically print-ready.
- A printer profile must come from the actual printer.
- CI remains enabled. Production automation must not bypass these gates or spend illustration budget on test/sample runs.
