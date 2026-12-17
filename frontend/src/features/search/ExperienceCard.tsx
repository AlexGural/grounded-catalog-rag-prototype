import type { ExperienceSummary } from "../../api/types";
import { formatDate } from "../../utils/formatDate";

export function ExperienceCard({
  experience,
  selected = false,
  onSelect,
}: {
  experience: ExperienceSummary;
  selected?: boolean;
  onSelect?: (experience: ExperienceSummary) => void;
}) {
  const className = ["card", onSelect ? "card-clickable" : "", selected ? "card-selected" : ""]
    .filter(Boolean)
    .join(" ");

  return (
    <div
      className={className}
      onClick={onSelect ? () => onSelect(experience) : undefined}
      role={onSelect ? "button" : undefined}
      tabIndex={onSelect ? 0 : undefined}
    >
      <h3>{experience.title}</h3>
      <p className="card-meta">
        {experience.venue}, {experience.city}
        {experience.distance_km !== null ? ` · ${experience.distance_km} km away` : ""}
      </p>
      <p className="card-meta">{experience.category}</p>
      <p className="card-meta">
        {formatDate(experience.date_from)} – {formatDate(experience.date_to)}
      </p>
      <p className="card-price">
        from {experience.price_from} {experience.currency}
      </p>
      {onSelect && (
        <p className="card-meta">{selected ? "✓ Showing stay options below" : "Tap for a stay"}</p>
      )}
    </div>
  );
}
