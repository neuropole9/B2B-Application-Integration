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

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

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
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response("quotation-b2b-session-v1")));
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

    const frame = await screen.findByTitle(
      "AlphaNumeric Quotation Studio",
    ) as HTMLIFrameElement;
    expect(new URL(frame.src).searchParams.get("b2b-session")).toBe("1");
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

  it("does not embed a standalone frontend without the shared-session marker", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response("<html>Sign in to quotation format</html>")));
    render(<MemoryRouter><QuotationsWorkspace /></MemoryRouter>);

    expect(await screen.findByRole("alert")).toBeTruthy();
    expect(screen.queryByTitle("AlphaNumeric Quotation Studio")).toBeNull();
  });
});
