# BrightSprout Publishing: book categories

BrightSprout is a general-purpose publishing studio for original books for children aged **0–13**. Colouring books remain supported, but are one product family rather than the universal template.

## Supported catalogue

- Picture books
- Storybooks and illustrated fiction
- Fairy tales and folktales
- Early-learning books
- Educational books
- Activity books
- Colouring books
- Puzzle and brain-games books
- Beginner readers
- Chapter books
- Comics and graphic stories
- Poetry and rhymes
- Knowledge and reference books
- STEM and experiment books
- Life-skills books

The category registry lives in `src/brightsprout/book_types.py`. It provides a starting page-count profile and guidance about illustration and companion editions. These are planning defaults, not rigid publishing laws.

## Age range

Every plan identifies a minimum and maximum intended age within 0–13. Broad planning bands are:

| Ages | Typical focus |
|---|---|
| 0–2 | Board-book concepts, sensory-safe visual simplicity, first words |
| 3–5 | Picture books, early concepts, short read-aloud stories |
| 6–8 | Beginner reading, foundational learning, simple puzzles |
| 9–10 | Longer stories, subject learning, multi-step activities |
| 11–13 | Chapter books, deeper explanations, complex puzzles and projects |

Age labels are not a substitute for checking reading level, developmental suitability, topic sensitivity and actual task difficulty.

## No universal page-count or companion-edition rule

The former 36-page A5 paired-edition requirement applies to the established colouring/activity production profile. It must not be imposed on every book.

- A picture book can be short and illustration-led.
- A chapter book can be longer and primarily text-led.
- A puzzle book should have a reliable answer key.
- An educational workbook may have a solutions edition when useful.
- A colouring book needs suitable line art; a storybook does not automatically need colouring pages.
- A companion edition is created only when the category and product brief call for one.

## Shared production requirements

All categories still require original or properly licensed content, age-appropriate language, factual checks where relevant, coherent page flow, accessible typography, print-safe layout, metadata and provenance. Activities must be genuinely solvable and independently checked. Safety instructions and adult-supervision notes are required where relevant, especially for experiments and practical projects.

## Book-plan validation

General-purpose plans use schema version 1 and are checked with:

```bash
brightsprout validate-plan path/to/book-plan.json
```

The validator checks shared metadata, age range, supported category, unique page IDs, page-count profile and optional trim/companion metadata. It does not claim to assess literary quality, factual correctness or visual quality; those require category-specific quality gates.
