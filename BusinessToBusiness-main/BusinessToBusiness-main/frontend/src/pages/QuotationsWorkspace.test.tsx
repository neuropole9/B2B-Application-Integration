// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter, Route, Routes, useLocation } from "react-router-dom";

vi.mock("../app/AuthContext", () => ({
  useAuth: () => ({
    user: {
      name: "Workspace Admin",
      role: "SUPER_ADMIN",
      workspaces: ["LIGHTING", "AUTOMATION"],
    },
    logout: async () => {},
    clerkEnabled: false,
  }),
}));

vi.mock("@clerk/react", () => ({
  UserButton: () => null,
}));

import Layout from "../app/Layout";
import QuotationsWorkspace from "./QuotationsWorkspace";

afterEach(cleanup);

function CurrentPath() {
  const location = useLocation();
  return <span data-testid="current-path">{location.pathname}</span>;
}

describe("Quotations workspace navigation", () => {
  it("uses the full viewport without rendering the B2B shell", () => {
    const { container } = render(
      <MemoryRouter
        initialEntries={["/app/automation/quotations-app"]}
      >
        <Routes>
          <Route path="/app/:workspace" element={<Layout />}>
            <Route
              path="quotations-app"
              element={<div>Quotation application</div>}
            />
          </Route>
        </Routes>
      </MemoryRouter>,
    );

    expect(container.querySelector(".quotation-fullscreen-shell")).toBeTruthy();
    expect(container.querySelector(".sidebar")).toBeNull();
    expect(container.querySelector(".main > .topbar")).toBeNull();
    expect(screen.getByText("Quotation application")).toBeTruthy();
  });

  it("returns to the previous workspace after a trusted frame Back message", async () => {
    render(
      <MemoryRouter
        initialEntries={[
          {
            pathname: "/app/automation/quotations-app",
            state: { returnTo: "/app/automation/projects/42" },
          },
        ]}
      >
        <Routes>
          <Route
            path="/app/:workspace/quotations-app"
            element={<QuotationsWorkspace />}
          />
          <Route path="/app/:workspace/*" element={<CurrentPath />} />
        </Routes>
      </MemoryRouter>,
    );

    const frame = screen.getByTitle(
      "AlphaNumeric Quotation Studio",
    ) as HTMLIFrameElement;
    window.dispatchEvent(
      new MessageEvent("message", {
        origin: "http://localhost:5174",
        source: frame.contentWindow,
        data: { type: "B2B_QUOTATIONS_BACK" },
      }),
    );

    expect(
      (await screen.findByTestId("current-path")).textContent,
    ).toBe("/app/automation/projects/42");
  });
});
