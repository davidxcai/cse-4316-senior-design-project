/**
 * The course: units → lessons → items, transcribed from curriculum.md "## Unit lesson plans".
 * Pure data. Edit this file when curriculum.md changes. See domain.md for the mapping choices.
 */
import type { Item } from "../recognition";
import { CULTURE_NOTES, type CultureNote } from "./cultureNotes";
import { itemKey } from "./signContent";

export type { CultureNote };

export type LessonKind = "lesson" | "quiz" | "review";

export type Lesson = {
  /** '1.1', '1.quiz', '2.review' / '4.review' / '5.final'. Stored in lesson_completions.lesson_id. */
  id: string;
  unitId: number;
  /** '1.1' for lessons, '' for quiz/review rows */
  label: string;
  title: string;
  kind: LessonKind;
  items: Item[];
  /** culture step content [S.24–26]; null = the lesson has no culture step */
  culture: CultureNote | null;
  /** quiz / review: ids of the regular lessons it covers, in order (used to spread questions evenly). [] for lessons */
  covers: string[];
};

export type Unit = {
  id: number;
  title: string;
  description: string;
  minutes: number;
  optional: boolean;
  /** the demo-mode-only look-alikes unit (DEMO_UNIT); not part of the course order */
  demo: boolean;
  /** lessons in order, then the unit quiz, then the review checkpoint if the unit has one */
  lessons: Lesson[];
};

/** Estimated minutes per row (lesson, quiz or review). Unit minutes = this × row count. A guess; tune with real sessions. */
export const MINUTES_PER_LESSON = 5;

// ---------------------------------------------------------------------------
// Item builders
// ---------------------------------------------------------------------------

const signs = (...glosses: string[]): Item[] => glosses.map((gloss) => ({ kind: "sign", gloss }));

const letters = (chars: string): Item[] => [...chars].map((char) => ({ kind: "letter", char }));

const numbers = (from: number, to: number): Item[] =>
  Array.from({ length: to - from + 1 }, (_, i) => ({ kind: "number", value: from + i }));

/** Union of the lessons' items, first occurrence wins, order kept. */
function mergeItems(lessons: readonly Lesson[]): Item[] {
  const seen = new Set<string>();
  const out: Item[] = [];
  for (const lesson of lessons) {
    for (const item of lesson.items) {
      const key = itemKey(item);
      if (!seen.has(key)) {
        seen.add(key);
        out.push(item);
      }
    }
  }
  return out;
}

// ---------------------------------------------------------------------------
// Lessons per unit (vocabulary track only; M2 sentence work isn't modeled here)
// ---------------------------------------------------------------------------

type LessonSpec = { n: number; title: string; items: Item[] };

const LESSON_SPECS: Record<number, LessonSpec[]> = {
  1: [
    { n: 1, title: "Greetings", items: signs("HELLO", "THANK-YOU", "PLEASE", "SORRY", "YES", "NO") },
    { n: 2, title: "Letters A–E", items: letters("ABCDE") },
    { n: 3, title: "Meeting Someone", items: signs("NAME", "MY", "YOUR", "NICE", "MEET", "DEAF", "HEARING") },
    { n: 4, title: "Numbers 1–10", items: numbers(1, 10) },
  ],
  // Demo unit (DEMO_UNIT_ID): only handshapes that look alike, to show the recognizer's edge cases. Groups follow
  // the handshape model's confusions (src/recognition/confusables.ts: M/N, R/U graded as one family; M→E, N→T
  // one-way) plus the classic ASL look-alikes (fist letters, I/J and D/Z by motion, letters that share a digit's shape).
  99: [
    { n: 1, title: "M · N · S", items: letters("MNS") },
    { n: 2, title: "A · E · S · T", items: letters("AEST") },
    { n: 3, title: "R · U · V · K", items: letters("RUVK") },
    { n: 4, title: "I · J · D · Z", items: letters("IJDZ") },
    { n: 5, title: "6 · 7 · 8 · 9", items: numbers(6, 9) },
    {
      n: 6,
      title: "V/2 · W/6 · F/9",
      items: [
        { kind: "letter", char: "V" },
        { kind: "number", value: 2 },
        { kind: "letter", char: "W" },
        { kind: "number", value: 6 },
        { kind: "letter", char: "F" },
        { kind: "number", value: 9 },
      ],
    },
  ],
};

/** Id of the demo-mode-only unit. Fits the lesson_id format check ('99.1', '99.quiz'), so completions save as usual. */
export const DEMO_UNIT_ID = 99;

type UnitSpec = { id: number; title: string; description: string; optional?: boolean; demo?: boolean };

const UNIT_SPECS: UnitSpec[] = [
  { id: 1, title: "Introducing Oneself", description: "Greetings, letters A–E, meeting someone, numbers 1–10" },
];

/** Review checkpoints (curriculum.md): which unit they close and which units they cover. */
// Units 2-10 and their reviews (A after 3, B after 6, Final after 10) aren't ported yet; the units-2-6 branch
// still follows the old 6-unit plan.
const REVIEWS: { unitId: number; id: string; title: string; covers: number[] }[] = [];

// ---------------------------------------------------------------------------
// Assembly
// ---------------------------------------------------------------------------

const regularLessons = (unitId: number): Lesson[] =>
  LESSON_SPECS[unitId].map(({ n, title, items }) => ({
    id: `${unitId}.${n}`,
    unitId,
    label: `${unitId}.${n}`,
    title,
    kind: "lesson",
    items,
    culture: CULTURE_NOTES[`${unitId}.${n}`] ?? null,
    covers: [],
  }));

function buildUnit(spec: UnitSpec): Unit {
  const lessons = regularLessons(spec.id);
  const rows: Lesson[] = [
    ...lessons,
    { id: `${spec.id}.quiz`, unitId: spec.id, label: "", title: "Unit Quiz", kind: "quiz", items: mergeItems(lessons), culture: null, covers: lessons.map((l) => l.id) },
  ];
  for (const review of REVIEWS.filter((r) => r.unitId === spec.id)) {
    const covered = review.covers.flatMap(regularLessons);
    rows.push({
      id: review.id,
      unitId: spec.id,
      label: "",
      title: review.title,
      kind: "review",
      items: mergeItems(covered),
      culture: null,
      covers: covered.map((l) => l.id),
    });
  }
  return {
    id: spec.id,
    title: spec.title,
    description: spec.description,
    minutes: MINUTES_PER_LESSON * rows.length,
    optional: spec.optional ?? false,
    demo: spec.demo ?? false,
    lessons: rows,
  };
}

/** The course, in order. Excludes DEMO_UNIT. */
export const UNITS: readonly Unit[] = UNIT_SPECS.map(buildUnit);

/** Look-alike letters and numbers. Shown only in demo mode (unitProgress); outside it, its lessons are locked. */
export const DEMO_UNIT: Unit = buildUnit({
  id: DEMO_UNIT_ID,
  title: "Look-alikes",
  description: "M/N/S, fist letters, R/U/V/K, I/J/D/Z, 6–9, letter vs number",
  demo: true,
});

const LESSONS_BY_ID = new Map([...UNITS, DEMO_UNIT].flatMap((u) => u.lessons).map((l) => [l.id, l]));

export function findLesson(id: string): Lesson | undefined {
  return LESSONS_BY_ID.get(id);
}

/** Includes DEMO_UNIT; callers decide whether it is visible (demo mode). */
export function findUnit(id: number): Unit | undefined {
  return id === DEMO_UNIT_ID ? DEMO_UNIT : UNITS.find((u) => u.id === id);
}

/** Every distinct item in the course (not DEMO_UNIT), in curriculum order. Distractor pool for Recognize questions. */
export const ALL_ITEMS: readonly Item[] = mergeItems(UNITS.flatMap((u) => u.lessons));
