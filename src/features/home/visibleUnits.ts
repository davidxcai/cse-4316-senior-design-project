import type { UnitProgress } from "../../domain/progress";

const AHEAD = 2;

/**
 * Default view: the current unit plus up to 2 ahead. Falls back to unit 1 (first row). The demo unit (present only in
 * demo mode) is always shown, last.
 */
export function visibleUnits(units: UnitProgress[], currentUnitId: number | null, showAll: boolean): UnitProgress[] {
  if (showAll) return units;
  const course = units.filter((u) => !u.unit.demo);
  const found = course.findIndex((u) => u.unit.id === currentUnitId);
  const start = found === -1 ? 0 : found;
  return [...course.slice(start, start + 1 + AHEAD), ...units.filter((u) => u.unit.demo)];
}
