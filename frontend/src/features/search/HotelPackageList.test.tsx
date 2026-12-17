import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import type { HotelPackageSummary } from "../../api/types";
import { HotelPackageList } from "./HotelPackageList";

const PACKAGE: HotelPackageSummary = {
  experience_id: 5,
  hotel: { id: 1, name: "Altstadt Hotel Aachen", city: "Aachen" },
  addons: [
    { id: 1, name: "Opera Night Package", description: "Dinner and a show.", price: "123.00", currency: "EUR" },
    { id: 2, name: "Airport Transfer", description: "Private transfer.", price: "45.00", currency: "EUR" },
  ],
};

describe("HotelPackageList / HotelPackageCard", () => {
  it("renders nothing when there are no packages", () => {
    const { container } = render(<HotelPackageList packages={[]} />);

    expect(container).toBeEmptyDOMElement();
  });

  it("shows only add-on names (not descriptions or prices) before a hotel is selected", () => {
    render(<HotelPackageList packages={[PACKAGE]} onSelect={vi.fn()} />);

    expect(screen.getByText("Opera Night Package · Airport Transfer")).toBeInTheDocument();
    expect(screen.queryByText("Dinner and a show.")).toBeNull();
    expect(screen.queryByText(/123.00/)).toBeNull();
  });

  it("shows full add-on details once the hotel is selected", () => {
    render(
      <HotelPackageList packages={[PACKAGE]} selectedId={1} onSelect={vi.fn()} />
    );

    expect(screen.getByText("Dinner and a show.")).toBeInTheDocument();
    expect(screen.getByText("123.00 EUR")).toBeInTheDocument();
    expect(screen.queryByText("Opera Night Package · Airport Transfer")).toBeNull();
  });

  it("prefers live (contextual) add-ons over the static preview once selected", () => {
    render(
      <HotelPackageList
        packages={[PACKAGE]}
        selectedId={1}
        onSelect={vi.fn()}
        liveAddons={[
          { id: 3, name: "Kids Welcome Pack", description: "Gift for kids.", price: "15.00", currency: "EUR" },
        ]}
      />
    );

    expect(screen.getByText("Kids Welcome Pack")).toBeInTheDocument();
    expect(screen.queryByText("Opera Night Package")).toBeNull();
  });

  it("calls onSelect with the hotel when its card is clicked", async () => {
    const user = userEvent.setup();
    const onSelect = vi.fn();
    render(<HotelPackageList packages={[PACKAGE]} onSelect={onSelect} />);

    await user.click(screen.getByText("Altstadt Hotel Aachen"));

    expect(onSelect).toHaveBeenCalledWith({ id: 1, name: "Altstadt Hotel Aachen", city: "Aachen" });
  });
});
