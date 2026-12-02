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

## Quality comes before volume

A title is complete only when every output required by its category passes content, artwork, answer-key (where applicable), and PDF preflight checks. Companion editions are optional and category-specific; the system must not count incomplete or failed titles as finished. Storybooks must cover the complete tale, not just reach a page-count threshold. The system should avoid duplicate concepts and illustrations, respect copyright and licensing, and keep a record of source/provenance for generated assets.

## Production architecture

- `book_types.py`: age-range, category and page-profile registry.
- `content_validation.py`: shared content safeguards, including the no-free-drawing rule for activity-style books.
- Specialist generators: story, early learning, education, puzzles, comics, reference, poetry, STEM and life skills (being added incrementally).
- Illustration providers: configurable fal.ai backend plus a local procedural fallback for testing.
- Layout and export: category-specific page templates and PDF production; the existing paired A5 colouring pipeline remains one specialised route.
- Quality control: age suitability, content accuracy, originality/provenance, activity answer verification and print preflight.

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

This is an instruction-generation stage, not an image renderer. The resulting JSON explicitly records `artwork_status: briefs_only_not_rendered`. The next integration must connect an approved image-generation backend, save generated assets with provenance, and run visual review gates before the PDFs can be treated as finished products.


## Fully local procedural illustration renderer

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

This is a real local renderer, not a prompt-only placeholder. It is an initial procedural illustration style, not yet equivalent to bespoke hand-drawn or diffusion-model artwork. The next quality milestones are richer pose libraries, broader object/animal vocabularies, page-specific composition rules, cover rendering, visual similarity checks, and print preflight. Generated art is marked with its method and provenance in the manifest.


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

The story planner is an original template-based first-draft engine, not a claim of literary perfection. It records story text and illustration notes on every page. The next creative milestone is connecting the plan to the fal.ai image-generation provider using the user's existing model endpoint, then implementing character-reference conditioning and visual quality gates. The exact fal.ai model ID will remain configurable and is intentionally not hard-coded until the user supplies it.


## fal.ai illustration backend (configurable)

BrightSprout now includes an optional fal.ai provider. The model endpoint is not hard-coded: supply the endpoint you already use when it is available. Credentials and endpoint IDs are runtime configuration, never source-code constants.

Install the optional provider:

```bash
python -m pip install -e ".[fal]"
```

Set these environment variables locally or as GitHub Actions Secrets:

- `FAL_KEY`: your fal.ai API key.
- `FAL_MODEL_ID`: the exact model endpoint, such as the endpoint ID shown in your fal.ai dashboard.
- `FAL_COLOR_ARGUMENTS_JSON`: JSON object matching the model's input schema. The `{prompt}` placeholder is replaced with the full-colour illustration prompt.
- `FAL_LINE_ARGUMENTS_JSON`: JSON object matching the model's image-to-image input schema. It must contain the `{reference_image_url}` placeholder in the model's supported reference-image field, as well as `{prompt}`.

Example only (the field names must match the selected model's actual schema):

```bash
FAL_COLOR_ARGUMENTS_JSON='{"prompt":"{prompt}","image_size":"portrait_4_3"}'
FAL_LINE_ARGUMENTS_JSON='{"prompt":"{prompt}","image_url":"{reference_image_url}"}'
```

Generate artwork:

```bash
brightsprout generate-fal-art catalogue/book-plan.json --output generated
```

For each page, the provider generates a colour reference first, uploads it to fal.ai, and then asks the configured model to create the black-and-white coloring version using that reference. This is intended to improve composition and character matching; automated visual QA must still verify the result. The generated manifest is marked `generated_pending_quality_validation` and must pass `validate-book` before PDF assembly.

The current adapter deliberately does not guess model-specific input field names. The model ID and both JSON argument templates must be configured for the exact model. Generation costs are incurred by fal.ai and should be monitored; the repository does not assume API usage is free.


## Artwork technical quality preflight

Run objective image checks on a generated manifest before PDF assembly:

```bash
brightsprout quality-report generated/book-generated-manifest.json --output build/quality-report.json
```

The report checks minimum image dimensions, preferred A5 300-DPI dimensions, visible colour in solution art, grayscale colouring art, white/open background area, visible line presence, heavy dark coverage and excessive grey shading. It records page-level failures and warnings.

These are technical screening checks only. They cannot reliably detect incorrect anatomy, awkward expressions, story mismatch, character identity drift or whether an illustration is commercially attractive. Those still require stronger vision-based evaluation and a visual review of the first model-specific prototype. A technical pass must never be presented as proof of artistic quality.


## General-purpose publishing architecture (new foundation)

The general-purpose catalogue and validator have been added without removing the established colouring/activity workflow. New categories use category-specific page-count profiles and can declare companion editions only when useful. The next implementation stages are specialist content engines (story, educational, puzzle, comic, reference and early-learning), category-specific layout templates, and matching quality gates. The fal.ai provider remains an optional configurable illustration backend; its exact model endpoint is still supplied through runtime configuration.


## Activity-book interaction rule

Children are not asked to create their own drawings in BrightSprout activity, puzzle or colouring plans. Activity prompts should use supplied illustrations and structured interactions such as colouring, circling, ticking, counting, matching, mazes, word searches, observation and answering questions. The plan validator rejects explicit free-drawing instructions. Colouring a supplied picture is allowed.

## Category-specific production

The general-purpose plan validator does not impose the 36-page A5 paired-edition format on every genre. It uses a minimum page profile for each category, enforces the 0–13 age boundary, and requires an answer-key companion for puzzle books. Storybooks, picture books, comics, poetry and reference books can use their own lengths, layouts and illustration densities. The older `validate-book` / `build-pair` commands remain specialised for the paired colouring/activity production manifest.
