import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { ExperienceSummary } from "../../api/types";
import { ResultsList } from "./ResultsList";

const BASE: ExperienceSummary = {
  id: 1,
  title: "Zoo Berlin Safari",
  category: "zoo",
  city: "Berlin",
  venue: "Zoo Berlin Safari",
  date_from: "2026-01-01",
  date_to: "2026-12-31",
  price_from: "33.00",
  currency: "EUR",
  distance_km: null,
};

describe("ResultsList / ExperienceCard", () => {
  it("renders nothing when there are no results", () => {
    const { container } = render(<ResultsList results={[]} />);

    expect(container).toBeEmptyDOMElement();
  });

  it("renders a card per result with title, price, and category", () => {
    render(
      <ResultsList
        results={[BASE, { ...BASE, id: 2, title: "Tropical Islands", category: "freizeitpark" }]}
      />
    );

    expect(screen.getByText("Zoo Berlin Safari")).toBeInTheDocument();
    expect(screen.getByText("Tropical Islands")).toBeInTheDocument();
    expect(screen.getAllByText("from 33.00 EUR")).toHaveLength(2);
  });

  it("omits the distance suffix when distance_km is null", () => {
    render(<ResultsList results={[BASE]} />);

    expect(screen.getByText("Zoo Berlin Safari, Berlin")).toBeInTheDocument();
  });

  it("shows the distance suffix when distance_km is set", () => {
    render(<ResultsList results={[{ ...BASE, distance_km: 17.6 }]} />);

    expect(screen.getByText("Zoo Berlin Safari, Berlin · 17.6 km away")).toBeInTheDocument();
  });

  it("displays the date range as DD-MM-YYYY, not the raw ISO wire format", () => {
    render(<ResultsList results={[BASE]} />);

    expect(screen.getByText("01-01-2026 – 31-12-2026")).toBeInTheDocument();
  });
});
