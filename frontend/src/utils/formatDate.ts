/** Presentation-only: the API stays ISO 8601 (`YYYY-MM-DD`) — this only
 * reformats for display, e.g. "2026-01-01" -> "01-01-2026". */
export function formatDate(iso: string): string {
  const [year, month, day] = iso.split("-");
  return `${day}-${month}-${year}`;
}
