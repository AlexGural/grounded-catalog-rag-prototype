import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { afterEach, vi } from "vitest";

// Vitest doesn't auto-register RTL's cleanup without `globals: true` — without this, DOM leaks between tests.
afterEach(() => {
  cleanup();
});

// jsdom has no layout engine and never implements scrollIntoView — a test-environment gap, not a real fallback.
Element.prototype.scrollIntoView = vi.fn();
