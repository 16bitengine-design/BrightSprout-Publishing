# BrightSprout Publishing

An autonomous, general-purpose children's publishing studio for original books across fiction, education, activities, puzzles, reference, comics, poetry and more, for children aged 0–13. Colouring books remain one supported category. Sales, printing and distribution are handled offline.

## Publishing scope

BrightSprout supports multiple book families rather than forcing every title into a colouring-book template:

- Picture books, storybooks, fairy tales and folktales.
- Early-learning, educational and beginner-reader books.
- Activity, colouring, puzzle and brain-games books.
- Chapter books, comics, poetry and rhymes.
- Knowledge/reference, STEM/experiment and life-skills books.

The intended audience is ages 0–13. Each title must declare an age range, reading level and category. Page count, trim size, illustration density and companion editions are selected for the specific product rather than imposed universally.

## General-purpose book planning

The category registry and shared plan validator are in `src/brightsprout/book_types.py`. Create a JSON plan with `schema_version`, `book_id`, `title`, `category`, `age_range`, and a unique-ID `pages` array, then run:

```bash
brightsprout validate-plan catalogue/my-book-plan.json
brightsprout render-book-pdfs catalogue/my-book-plan.json --output build/pdfs
brightsprout create-early-learning-plan --age-band 3-5 --pages 8
brightsprout create-reference-book-plan --age-band 6-8 --pages 12
brightsprout create-stem-plan --age-band 9-10 --pages 8
brightsprout create-comic-plan --age-band 6-8 --pages 8
```

The validator enforces the 0–13 audience boundary, supported categories, unique page IDs and category-specific minimum page profiles. It does not claim to judge literary quality, factual correctness or illustration quality; specialist quality gates are required for those.

## Established colouring/activity product standards

The following requirements remain the defaults for the existing paired colouring/activity pipeline. They are not universal requirements for picture books, chapter books, comics, poetry or reference books.

- Standard trim: A5 (148 × 210 mm).
- Standard interior: at least 36 pages; covers are separate.
- Original edition: black-and-white line art and age-appropriate activities.
- Solution edition: page-for-page companion with suggested coloured examples and verified activity answers.
- Both editions share the same page numbering, trim size, and layout.
- Print-ready PDF output and repeatable quality checks are required.

## Premium fairy-tale and folktale colouring books

When a fairy tale or folktale is produced specifically as a paired colouring product, it is a separate premium category, not a standard-length colouring book.

- They must contain at least 36 interior pages.
- The page count must increase whenever necessary to tell and illustrate the complete tale.
- The story must retain its beginning, main characters, important events, turning point/climax, and satisfying resolution. Story events must not be omitted or squeezed together merely to hit a page target.
- Every story colouring edition must have a matching full-colour solution edition with the same number of interior pages and matching page numbers. Ordinary storybooks and picture books do not automatically require a solution edition.
- Premium pricing must be higher than the standard-book price. The price should reflect the final page count, illustration workload, and verified printing cost; it must not be forced into the standard-book price targets.

## Commercial planning targets

These are planning targets for standard books, not confirmed printer quotations:

- Original edition retail target: UGX 8,000.
- Solution edition retail target: UGX 10,000.
- Bundle retail target: UGX 15,000.
- Premium storybooks must be priced above standard editions according to their actual production scope.
- Printing-cost targets must be validated with local bulk-printer quotations before being treated as production limits.

## Weekly production cadence

BrightSprout targets **three complete books per week**, produced **one book at a time**. The next book does not enter production until the current book has completed its required writing, illustration, companion-edition, editorial, technical and print-preflight stages.

A book is the weekly production unit. If its category requires a solution or answer edition, that companion is produced alongside the main book and is **not counted as a second book**. Both editions must pass their relevant checks together before the book is counted as complete.

The three-book target is a planning goal, never permission to rush, lower standards, skip artwork or content review, or mark a failed/incomplete title as finished. Any unfinished book carries forward; the system does not start a second book merely to keep a calendar moving. The machine-readable policy is `production/production-cadence.json`.

## Quality comes before volume

A title is complete only when every output required by its category passes content, artwork, answer-key (where applicable), and PDF preflight checks. Companion editions are optional and category-specific; the system must not count incomplete or failed titles as finished. Storybooks must cover the complete tale, not just reach a page-count threshold. The system should avoid duplicate concepts and illustrations, respect copyright and licensing, and keep a record of source/provenance for generated assets.

## Production architecture

- `book_types.py`: age-range, category and page-profile registry.
- `content_validation.py`: shared content safeguards, including the no-free-drawing rule for activity-style books.
- Specialist generators: story, early learning, education, puzzles, comics, reference, poetry, STEM and life skills (being added incrementally).
- Illustrations: provider-neutral planning and attachment, local procedural artwork for colouring/activity drafts and technical tests, plus fal.ai FLUX.2 Flash for premium storybook illustrations only.
- Layout and export: a general-purpose draft PDF renderer supports storybooks, maths workbooks, puzzle books, early-learning books, knowledge/reference books, supervised STEM activity books and comic scripts. Matching answer-key PDFs are produced where appropriate. The existing paired A5 colouring pipeline remains a separate specialised route.
- Quality control: age suitability, content accuracy, originality/provenance, activity answer verification and print preflight.

## Development status

This repository currently contains the project specification and initial automation foundation. The illustration planner creates prompt packages; the integrated fal.ai illustration backend can generate artwork, but cannot certify its artistic quality. The general-purpose PDF renderer produces review proofs across the current picture-book, fairy-tale/folktale, story, maths, reading-comprehension, puzzle, early-learning, reference, STEM, comic, beginner-reader, chapter-book, poetry, life-skills and activity-book families; unrendered story and comic illustrations are explicitly marked as placeholders. No title should be treated as commercially complete until final artwork, editorial review and print preflight have passed.

## fal.ai illustration generation\n\nThe only external image-generation service is fal.ai FLUX.2 Flash (`fal-ai/flux-2/flash`), with its Flash edit endpoint used when page art needs character/style reference images. fal.ai is called only by `generate-storybook-artwork` for character sheets and illustration assets. It is never used for manuscript text, puzzles, answer keys, book planning, page layout or PDF rendering. The workflow reads `FAL_KEY` from GitHub Actions Secrets and enforces an estimated spend cap before making requests. Generated files are review assets, not automatically approved for publication.\n\n## Run checks locally

```bash
python -m pip install -e ".[dev]"
pytest
python -m brightsprout validate-spec
```

## Privacy and credentials

Never commit API keys, passwords, access tokens, private customer data, or other secrets. Store the fal.ai key as the GitHub Actions secret FAL_KEY. It is used only by the illustration-generation workflow. Generated books and assets should be reviewed for licensing and child-safety requirements before release.


## Production engine (initial implementation)

The first production-engine milestone is now in `src/brightsprout/production.py`:

- Validates versioned JSON manifests for the paired colouring/activity production profile, including unique page IDs, at least 36 interior pages, and the presence of both original and solution artwork for every page.
- For fairy-tale and folktale books, requires all five story-structure checkpoints and premium original/solution prices above the standard planning prices (UGX 8,000 and UGX 10,000).
- Builds two separate A5 interior PDFs from the same ordered page manifest, preserving page-for-page pairing and page numbers.
- Reopens both PDFs for page-count and A5-dimension preflight checks.

Commands:

```bash
brightsprout validate-book path/to/book.json
brightsprout build-pair path/to/book.json --output build/
```

A manifest uses `schema_version: 1`, a `book_id`, `title`, `book_type`, and an ordered `pages` array. Each page contains a unique `page_id`, `original_art` and `solution_art` paths relative to the manifest. Storybooks also declare all five `story_beats` and `pricing_ugx` values for both editions.

**Important current limitation:** this milestone assembles and validates supplied artwork; it does not yet generate the finished illustrations, write complete stories, design covers, or prove the artistic quality of the images. Those are subsequent production stages. The engine intentionally rejects missing art instead of quietly filling pages with low-quality placeholders. No sample title is considered finished until the complete creative pipeline and full print preflight are in place.


### Storyboard and illustration-brief stage

The `create-art-briefs` command turns a page-by-page book plan into paired prompts for:
- original black-and-white coloring line art;
- a full-colour reference illustration with matching composition and characters.

For storybooks, the storyboard must cover every required story beat with at least one illustrated page. Each page needs a unique ID and a concrete scene description.

```bash
brightsprout create-art-briefs path/to/book-plan.json --output build/illustration-briefs.json
```

This is an instruction-generation stage, not an image renderer. The resulting JSON explicitly records `artwork_status: briefs_only_not_rendered`. A future image-generation backend must save generated assets with provenance and run visual review gates before the PDFs can be treated as finished products.


## Local procedural artwork for colouring/activity drafts and technical tests

The repository now includes a first code-only illustration engine. It uses Python and Pillow to draw original storybook scenes locally, with no image API, subscription, external model, or network connection.

The renderer creates two paired PNGs per page:
- black-and-white outlined coloring artwork;
- a full-colour reference with the same scene and character placement.

Output canvas: 1748 × 2480 pixels (A5 at approximately 300 DPI). The current renderer supports a reusable cast of friendly animals, consistent face/silhouette construction, and scene cues such as forests, rivers, gardens, books, play, stars and hills. It is deterministic: the same page plan produces the same art.

Example:

```bash
brightsprout render-book-plan path/to/book-plan.json --output generated
brightsprout validate-book path/to/book-generated-manifest.json
brightsprout build-pair path/to/book-generated-manifest.json --output generated/pdfs
```

This deterministic renderer remains available for the paired colouring/activity pipeline and technical tests. It is not used for premium storybook illustrations because its geometric style does not meet BrightSprout's approved visual standard. Storybook art must use the fal.ai-generated illustrations or supplied original professional artwork.


## Autonomous story planning milestone

The repository now includes a deterministic original story planner. It creates a complete page-by-page African woodland adventure with a protagonist, supporting cast, story text, illustration descriptions, and coverage of all five required narrative beats. The default story is 38 pages; the page count can be expanded without dropping the narrative arc.

Create a story plan without manually writing JSON:

```bash
brightsprout create-story-plan
```

Customise the title, hero, setting, age band, length, and output path:

```bash
brightsprout create-story-plan --title "The Clever Little Tortoise" --hero turtle --setting "African savanna" --age-band 5-7 --pages 40 --output catalogue/tortoise.json
```

The story planner is an original template-based first-draft engine, not a claim of literary perfection. It records story text and illustration notes on every page. The fal.ai FLUX.2 Flash illustration backend is integrated with character-reference conditioning, page-by-page generation, cost limits and A5 export. Visual quality gates remain necessary before commercial release.


## Artwork technical quality preflight

Run objective image checks on a generated manifest before PDF assembly:

```bash
brightsprout quality-report generated/book-generated-manifest.json --output build/quality-report.json
```

The report checks minimum image dimensions, preferred A5 300-DPI dimensions, visible colour in solution art, grayscale colouring art, white/open background area, visible line presence, heavy dark coverage and excessive grey shading. It records page-level failures and warnings.

These are technical screening checks only. They cannot reliably detect incorrect anatomy, awkward expressions, story mismatch, character identity drift or whether an illustration is commercially attractive. Those still require stronger vision-based evaluation and a visual review of the first model-specific prototype. A technical pass must never be presented as proof of artistic quality.


## General-purpose publishing architecture (new foundation)

The general-purpose catalogue and validator have been added without removing the established colouring/activity workflow. New categories use category-specific page-count profiles and can declare companion editions only when useful. The next implementation stages are specialist content engines (story, educational, puzzle, comic, reference and early-learning), category-specific layout templates, and matching quality gates. The fal.ai FLUX.2 Flash backend is integrated behind a focused adapter and is invoked only for illustration assets; story writing, puzzles, answer keys, planning, layout and PDF generation remain local code.


## Activity-book interaction rule

Children are not asked to create their own drawings in BrightSprout activity, puzzle or colouring plans. Activity prompts should use supplied illustrations and structured interactions such as colouring, circling, ticking, counting, matching, mazes, word searches, observation and answering questions. The plan validator rejects explicit free-drawing instructions. Colouring a supplied picture is allowed.

## Category-specific production

The general-purpose plan validator does not impose the 36-page A5 paired-edition format on every genre. It uses a minimum page profile for each category, enforces the 0–13 age boundary, and requires an answer-key companion for puzzle books. Storybooks, picture books, comics, poetry and reference books can use their own lengths, layouts and illustration densities. The older `validate-book` / `build-pair` commands remain specialised for the paired colouring/activity production manifest.


## Visual design system and cover proofs

BrightSprout now has four reusable visual themes: Bright Sprout, Ocean, Woodland and Cosmic. Interior PDFs use the selected `design_theme` and adapt typography to the declared age range. If no theme is selected, the Bright Sprout theme is used.

A front-cover design proof can be created from any validated general-purpose book plan:

```bash
brightsprout render-book-cover catalogue/my-book-plan.json --output build/cover-proof.pdf
```

The proof includes title/subtitle, age range, category, BrightSprout branding and a reserved artwork area. It is a front-cover concept only: it does not contain final illustration, spine width, back-cover production copy, bleed or printer-specific wrap dimensions. It must not be sent to a printer as a finished cover.


## Additional book-family generators

The following first-draft generators now have dedicated CLI commands and category-aware PDF layouts:

```bash
brightsprout create-picture-book-plan --age-band 3-5 --pages 12
brightsprout create-fairy-tale-plan --age-band 5-7 --pages 36
brightsprout create-beginner-reader-plan --age-band 6-8 --pages 8
brightsprout create-chapter-book-plan --age-band 9-10 --pages 24
brightsprout create-poetry-book-plan --age-band 6-8 --pages 12
brightsprout create-reading-comprehension-plan --age-band 6-8 --pages 8
brightsprout create-life-skills-plan --age-band 6-8 --pages 8
brightsprout create-activity-book-plan --age-band 6-8 --pages 12
```

Life-skills and activity titles include matched answer-guide plans. Activity pages use selection, matching, counting and observation; no freehand drawing is requested. These are original structured drafts, not finished editorial manuscripts. The PDF renderer gives beginner readers, chapter books, poetry, life-skills pages and activity pages distinct content treatments. Illustration briefs remain placeholders until finished artwork is supplied and inspected. Current curated generators reject requests beyond their distinct content-bank size instead of silently repeating pages; the banks must be expanded before longer editions are offered.


## Integrity-checked review packages

Build a reproducible review package from any valid general-purpose plan:

```bash
brightsprout build-review-package catalogue/my-book-plan.json --output build/my-book-review
brightsprout validate-review-package build/my-book-review
```

The package contains the source plan, interior PDF(s), a front-cover design proof, a SHA-256 manifest and a ZIP archive. Validation checks file integrity and PDF page counts. The manifest deliberately keeps commercial release blocked until illustration quality, editorial, educational/safety and printer-specific checks are completed. A passing package-integrity check is not a print-readiness or artistic-quality approval. The CI workflow also retains its generated review-draft PDFs and package files as a seven-day GitHub Actions artifact for inspection.


## End-to-end paired colouring-book production

For a complete 36+ page fairy-tale/folktale plan, the paired colouring workflow can now generate line-art and colour-reference assets, run technical image preflight, build matching A5 interior PDFs and package the outputs:

```bash
brightsprout create-fairy-tale-plan --age-band 5-7 --pages 36
brightsprout build-colouring-book catalogue/fairy-tale.json --output build/fairy-tale-review
brightsprout validate-colouring-package build/fairy-tale-review
```

The package includes every generated image, the artwork manifest, technical quality report, original and solution PDFs, checksums and a ZIP archive. The renderer uses deterministic local procedural artwork, selects up to three declared characters actually mentioned on each page, varies page compositions and adds action-specific poses to avoid exact repeated images. This is a functional technical pipeline, not a claim that the procedural artwork is commercially attractive: artistic review, cover artwork and printer-specific preflight remain release blockers.


## Autonomous starter-catalogue batch

BrightSprout can now generate a starter catalogue without manually entering book titles or topics:

```bash
brightsprout produce-catalogue-batch --output build/starter-catalogue
brightsprout validate-catalogue-batch build/starter-catalogue
```

The batch currently creates 16 distinct review packages spanning a toddler first-words picture book, picture books, storybooks, long-form folktales, early learning, mathematics, reading comprehension, puzzles, activities, beginner readers, chapter books, poetry, life skills, reference, STEM and comics. It records unique book IDs and validates each package. All outputs remain review drafts; this is automated starter-catalogue production, not permission to publish unchecked content.


A back/spine/front full-wrap layout proof can be rendered when the printer supplies the exact trim, bleed, spine and safe-area measurements:

```bash
brightsprout render-full-wrap-cover catalogue/my-book-plan.json \
  --printer-spec catalogue/examples/a5-printer-profile.example.json \
  --output build/full-wrap-cover-proof.pdf
```

The included A5 profile is explicitly a sample, not a printer quotation. Replace its values with the selected printer's confirmed measurements. The result is a layout proof with artwork and barcode placeholders; it is not PDF/X-certified or print-ready.


## Provider-neutral illustration attachment

When high-resolution illustrations are available from a local art workflow, attach them without binding BrightSprout to a specific image provider:

For an entirely local draft, the code renderer can also create full-colour illustrations for picture books, storybooks, folktales and beginner readers:

```bash
brightsprout render-storybook-artwork catalogue/my-book-plan.json \
  --output-dir build/my-book-art \
  --output-plan build/my-book-with-artwork.json
brightsprout build-review-package build/my-book-with-artwork.json \
  --output build/my-book-review
```

These procedural images are useful for layout and pipeline testing only. The release manifest explicitly blocks them pending artistic review; they are not a substitute for commercially approved illustrations.

```bash
brightsprout attach-page-artwork catalogue/my-book-plan.json \
  --artwork-dir build/my-book-art \
  --output build/my-book-with-artwork.json
brightsprout build-review-package build/my-book-with-artwork.json \
  --output build/my-book-review
```

Name each image after its page ID (for example, `page-001.png`). The attachment step checks missing files, duplicates, image mode, trim aspect ratio and minimum 300-DPI pixel dimensions. Attached artwork is embedded in the interior PDF and copied into the review package. Passing these technical checks does not certify character consistency, composition, originality or artistic quality.


## Current implementation status and release boundary

**Implemented and exercised in CI:** the shared book-plan schema; 16 automated starter-catalogue recipes; specialist generators for the supported book families; companion answer-key checks; review-package assembly and checksum validation; paired 36+ page colouring-book production; printer-profile full-wrap cover proofs; and a provider-neutral path for attaching high-resolution illustrations to picture books, storybooks, folktales and beginner readers.

**Not yet commercially complete:** the local procedural illustrations are technical drafts, not approved commercial artwork. The fal.ai FLUX.2 Flash illustration backend is integrated; generated samples still require visual approval. Attached external artwork can be embedded, but character consistency, originality and artistic quality still require visual review. Editorial, factual and child-safety review must be completed. Full-wrap covers still need final artwork and the chosen printer's confirmed measurements, colour profile and PDF/X or equivalent production requirements. Review PDFs and sample printer profiles must not be treated as final print files.

The catalogue and CI workflows deliberately keep every generated title marked as a review draft until those release gates are satisfied.


## fal.ai premium storybook illustration backend

BrightSprout uses fal.ai FLUX.2 Flash exclusively for illustration assets. The text-to-image endpoint creates original character reference sheets; the Flash edit endpoint uses those references to guide page illustrations and improve character continuity. Images are exported to the A5 1748 × 2480 px, 300-DPI canvas. This upscaling is a print-layout preparation step, not proof that the source image contains native 300-DPI detail.

The backend estimates output-image cost plus reference-image input cost before making requests and refuses runs above the configured spending cap. The current output target is 1444 × 2048 px; final A5 assets are resampled to 1748 × 2480 px. fal.ai pricing is USD 0.005 per megapixel for FLUX.2 Flash; edit requests also incur reference-image input charges. Check the current model pricing before production runs: https://fal.ai/models/fal-ai/flux-2/flash.

Set `FAL_KEY` as a GitHub Actions repository secret. Never put the key in a plan, source file, log, or commit. It is passed only to the illustration-generation workflow.

```bash
brightsprout create-story-illustration-plan catalogue/my-storybook.json --output build/illustration-briefs.json
brightsprout generate-storybook-artwork build/illustration-briefs.json --output-dir build/generated-storybook-art --max-estimated-cost-usd 1
brightsprout attach-page-artwork catalogue/my-storybook.json --artwork-dir build/generated-storybook-art --output build/my-storybook-with-artwork.json
brightsprout build-review-package build/my-storybook-with-artwork.json --output build/my-storybook-review
```

The manual GitHub Actions workflow **Generate premium storybook illustrations** uses `FAL_KEY`, enforces a spending cap, and uploads an illustrated review package. An optional approved style-reference image can be supplied. fal.ai is not used for manuscript writing, puzzle generation, answer keys, book planning, page layout or PDF rendering; those remain local BrightSprout code.

API success and image-dimension checks do not certify attractive composition, accurate anatomy, story fidelity, character identity consistency or commercial suitability. All generated books remain review drafts until visual, editorial and print-production gates pass. Do not treat a successful API call or PDF build as artistic approval.


## BrightSprout playful learning and support-material standard

A playful, age-appropriate editorial voice is required across every catalogue category. Early mathematics should use concrete visual models where useful (for example, illustrated fruit groups before abstract addition). Activity plans may declare `support_materials` as a list of names or `{ "name": "..." }` records; the PDF renderer prints these in a clear “You will need” section. Book authors should include the corresponding printable cards, cut-outs, templates or picture banks in the plan/package whenever the activity depends on them. Practical-skills titles should teach through child-sized stories, illustrations, safe projects and guided practice. Donated and retail editions share the same quality bar.


## Balanced publishing cycles

BrightSprout uses a persistent field-by-field cycle ledger at
`production/cycle-state.json`. The scheduler reserves only the first unfinished
field, allows one active book, and will not begin another cycle until every
registered field in the current cycle has a completed release. Failed builds
return to the same field for retry. Required answer or solution editions remain
part of their parent book's production unit.

The weekly target is three completed books, not three reservations. It never
permits fields to be skipped or release checks to be bypassed.

Useful commands after installing the project:

```bash
brightsprout-cycle status
brightsprout-cycle produce --ideas build/book-ideas.json
brightsprout-cycle fail --reason "Describe the failed production gate"
brightsprout-cycle complete --package build/path/to/package --report build/release-report.json
```

The `produce` command creates a draft package and keeps the field reserved.
Draft packages are not commercially ready by default; the completion command
must only be used with verified release evidence after every applicable
illustration, editorial, educational, companion-edition and print gate passes.
