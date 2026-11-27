import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { describe, expect, it } from "vitest";
import { App } from "./App";

describe("App", () => {
  it("muestra el título y la navegación inicial", () => {
    render(
      <MemoryRouter>
        <App />
      </MemoryRouter>,
    );

    expect(screen.getByRole("heading", { name: "QueryLens" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Consultar" })).toBeInTheDocument();
  });
});
