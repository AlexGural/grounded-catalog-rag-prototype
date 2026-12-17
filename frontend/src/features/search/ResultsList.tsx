import type { ExperienceSummary } from "../../api/types";
import { ExperienceCard } from "./ExperienceCard";

export function ResultsList({
  results,
  selectedId,
  onSelect,
}: {
  results: ExperienceSummary[];
  selectedId?: number | null;
  onSelect?: (experience: ExperienceSummary) => void;
}) {
  if (results.length === 0) return null;
  return (
    <div className="results-grid">
      {results.map((experience) => (
        <ExperienceCard
          key={experience.id}
          experience={experience}
          selected={experience.id === selectedId}
          onSelect={onSelect}
        />
      ))}
    </div>
  );
}
