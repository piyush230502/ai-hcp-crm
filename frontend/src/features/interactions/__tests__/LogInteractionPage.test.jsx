import React from "react";
import { describe, expect, it, vi, beforeEach } from "vitest";
import {
  render,
  screen,
  fireEvent,
  waitFor,
  within,
} from "@testing-library/react";
import "@testing-library/jest-dom";
import { App } from "../../../app/App";
import { createAppStore } from "../../../app/store";

function mockJsonResponse(body, { ok = true, status = 200 } = {}) {
  return {
    ok,
    status,
    json: async () => body,
    text: async () => JSON.stringify(body),
  };
}

function mockFetchByRoute(routes) {
  const defaultSession = {
    authenticated: true,
    expires_at: new Date(Date.now() + 30 * 60 * 1000).toISOString(),
    expires_in_seconds: 1800,
  };
  return vi.spyOn(globalThis, "fetch").mockImplementation(async (url, init) => {
    const method = (init?.method || "GET").toUpperCase();
    const key = `${method} ${String(url).split("?")[0]}`;
    if (routes[key]) {
      return routes[key](url, init);
    }
    if (key === "GET /api/v1/auth/session") {
      return mockJsonResponse(defaultSession);
    }
    if (key === "POST /api/v1/auth/logout") {
      return mockJsonResponse({ authenticated: false, message: "Signed out." });
    }
    if (method === "GET" && String(url).startsWith("/api/v1/interactions?")) {
      return mockJsonResponse([]);
    }
    throw new Error(`Unexpected fetch: ${key}`);
  });
}

describe("LogInteractionPage", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("renders sidebar, AI-locked form fields, and assistant", async () => {
    mockFetchByRoute({});
    const store = createAppStore();
    render(<App store={store} />);

    expect(
      await screen.findByRole("navigation", { name: "Interaction History" })
    ).toBeInTheDocument();
    expect(
      screen.getByRole("region", { name: "HCP Interaction Form" })
    ).toBeInTheDocument();
    expect(
      screen.getByRole("complementary", { name: "AI Interaction Assistant" })
    ).toBeInTheDocument();

    const hcpInput = await screen.findByLabelText(/HCP Name/i);
    expect(hcpInput).toHaveAttribute("aria-disabled", "true");
    expect(hcpInput).toHaveAttribute("readonly");

    const hcpWrapper = hcpInput.closest("[data-field-name='hcp_name']");
    fireEvent.click(hcpWrapper);
    expect(within(hcpWrapper).getByRole("status")).toHaveTextContent(
      /AI-populated only\. Use the AI Assistant/i
    );
  });

  it("opens the read-only print preview dialog without saving", async () => {
    const fetchMock = mockFetchByRoute({
      "POST /api/v1/interactions/preview": () =>
        mockJsonResponse({
          document_title: "HCP Interaction Record",
          is_saved: false,
          id: null,
          generated_at: "2026-12-20T06:00:00Z",
          fields: {
            hcp_name: "Dr. Draft",
            interaction_type: null,
            interaction_date: null,
            interaction_time: null,
            attendees: null,
            topics_discussed: "Clinical overview",
            materials_shared: null,
            samples_distributed: null,
            hcp_sentiment: null,
            outcomes: null,
            follow_up_actions: null,
            ai_summary: null,
          },
        }),
    });

    HTMLDialogElement.prototype.showModal = function () {
      this.open = true;
    };
    HTMLDialogElement.prototype.close = function () {
      this.open = false;
    };

    const store = createAppStore();
    render(<App store={store} />);

    fireEvent.click(await screen.findByRole("button", { name: "Preview" }));

    await waitFor(() => {
      expect(screen.getByText("HCP Interaction Record")).toBeInTheDocument();
    });
    expect(screen.getByText("Dr. Draft")).toBeInTheDocument();
    expect(screen.getByText("Unsaved Draft")).toBeInTheDocument();
    expect(screen.getAllByText("Not provided").length).toBeGreaterThan(0);
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/v1/interactions/preview",
      expect.objectContaining({ method: "POST" })
    );
  });

  it("populates the form from the AI agent response and clears without deleting saved records", async () => {
    const fetchMock = mockFetchByRoute({
      "POST /api/v1/agent/chat": () =>
        mockJsonResponse({
          reply: "Captured Dr. Amit and positive sentiment.",
          extracted_fields: {
            title: "Dr. Amit — XYZ Meeting",
            hcp_name: "Dr. Amit",
            interaction_date: "2026-12-20",
            hcp_sentiment: "Positive",
          },
          form_state: {
            hcp_name: "Dr. Amit",
            interaction_type: "Meeting",
            interaction_date: "2026-12-20",
            interaction_time: null,
            attendees: null,
            topics_discussed: "XYZ Product",
            materials_shared: ["Product Brochure"],
            samples_distributed: null,
            hcp_sentiment: "Positive",
            outcomes: null,
            follow_up_actions: null,
            ai_summary: "Positive meeting with Dr. Amit.",
          },
          action: "populate_form",
          saved_interaction: null,
          preview_data: null,
          cleared: false,
          tools_used: [],
          model_used: "gpt-6-luna",
        }),
      "POST /api/v1/interactions/clear": () =>
        mockJsonResponse({
          cleared: true,
          message:
            "Unsaved interaction form state cleared. Saved records were not modified.",
          form_state: {
            hcp_name: null,
            interaction_type: null,
            interaction_date: null,
            interaction_time: null,
            attendees: null,
            topics_discussed: null,
            materials_shared: null,
            samples_distributed: null,
            hcp_sentiment: null,
            outcomes: null,
            follow_up_actions: null,
            ai_summary: null,
          },
        }),
    });

    const store = createAppStore();
    render(<App store={store} />);

    fireEvent.click(
      await screen.findByText(/Today I met Dr\. Amit about XYZ product/i)
    );

    await waitFor(() => {
      expect(screen.getByLabelText(/HCP Name/i)).toHaveValue("Dr. Amit");
    });
    expect(screen.getByLabelText(/Materials Shared/i)).toHaveValue(
      "Product Brochure"
    );

    fireEvent.click(screen.getByRole("button", { name: "Clear Form" }));
    await waitFor(() => {
      expect(screen.getByLabelText(/HCP Name/i)).toHaveValue("");
    });
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/v1/interactions/clear",
      expect.objectContaining({ method: "POST" })
    );
  });

  it("shows a success toast and prepends the saved record with title to the sidebar", async () => {
    mockFetchByRoute({
      "POST /api/v1/agent/chat": () =>
        mockJsonResponse({
          reply: "Captured all required fields for Dr. Amit.",
          extracted_fields: {
            title: "Dr. Amit — XYZ Efficacy",
            hcp_name: "Dr. Amit",
            interaction_type: "Meeting",
            interaction_date: "2026-12-20",
          },
          form_state: {
            hcp_name: "Dr. Amit",
            interaction_type: "Meeting",
            interaction_date: "2026-12-20",
            interaction_time: null,
            attendees: null,
            topics_discussed: "XYZ Product",
            materials_shared: null,
            samples_distributed: null,
            hcp_sentiment: "Positive",
            outcomes: null,
            follow_up_actions: null,
            ai_summary: null,
          },
          action: "populate_form",
          saved_interaction: null,
          preview_data: null,
          cleared: false,
          tools_used: [],
          model_used: "gpt-6-luna",
        }),
      "POST /api/v1/interactions": () =>
        mockJsonResponse({
          id: 7,
          title: "Dr. Amit — XYZ Efficacy",
          hcp_name: "Dr. Amit",
          interaction_type: "Meeting",
          interaction_date: "2026-12-20",
          interaction_time: null,
          attendees: null,
          topics_discussed: "XYZ Product",
          materials_shared: null,
          samples_distributed: null,
          hcp_sentiment: "Positive",
          outcomes: null,
          follow_up_actions: null,
          ai_summary: null,
          created_at: "2026-12-20T08:00:00Z",
          updated_at: "2026-12-20T08:00:00Z",
        }),
    });

    const store = createAppStore();
    render(<App store={store} />);

    fireEvent.click(
      await screen.findByText(/Today I met Dr\. Amit about XYZ product/i)
    );
    await waitFor(() => {
      expect(
        screen.getByRole("button", { name: "Log Interaction" })
      ).toBeEnabled();
    });

    fireEvent.click(screen.getByRole("button", { name: "Log Interaction" }));

    await waitFor(() => {
      expect(
        screen.getAllByText("Interaction #7 saved successfully.").length
      ).toBeGreaterThan(0);
    });
    expect(screen.getByText("Saved #7")).toBeInTheDocument();
    const sidebar = screen.getByRole("navigation", {
      name: "Interaction History",
    });
    expect(
      within(sidebar).getByText("Dr. Amit — XYZ Efficacy")
    ).toBeInTheDocument();
  });

  it("shows an error toast and keeps draft unsaved when Log Interaction fails", async () => {
    mockFetchByRoute({
      "POST /api/v1/agent/chat": () =>
        mockJsonResponse({
          reply: "Captured all required fields for Dr. Amit.",
          extracted_fields: {
            hcp_name: "Dr. Amit",
            interaction_type: "Meeting",
            interaction_date: "2026-12-20",
          },
          form_state: {
            hcp_name: "Dr. Amit",
            interaction_type: "Meeting",
            interaction_date: "2026-12-20",
            interaction_time: null,
            attendees: null,
            topics_discussed: "XYZ Product",
            materials_shared: null,
            samples_distributed: null,
            hcp_sentiment: null,
            outcomes: null,
            follow_up_actions: null,
            ai_summary: null,
          },
          action: "populate_form",
          saved_interaction: null,
          preview_data: null,
          cleared: false,
          tools_used: [],
          model_used: "gpt-6-luna",
        }),
      "POST /api/v1/interactions": () =>
        mockJsonResponse(
          { detail: "Database connection refused" },
          { ok: false, status: 500 }
        ),
    });

    const store = createAppStore();
    render(<App store={store} />);

    fireEvent.click(
      await screen.findByText(/Today I met Dr\. Amit about XYZ product/i)
    );
    await waitFor(() => {
      expect(
        screen.getByRole("button", { name: "Log Interaction" })
      ).toBeEnabled();
    });

    fireEvent.click(screen.getByRole("button", { name: "Log Interaction" }));

    await waitFor(() => {
      expect(
        screen.getAllByText("Database connection refused").length
      ).toBeGreaterThan(0);
    });
    expect(screen.getByText("Draft · Unsaved")).toBeInTheDocument();
    expect(screen.queryByText(/Saved #/)).not.toBeInTheDocument();
  });

  it("loads a saved interaction from the sidebar and resets on + New", async () => {
    const savedRecord = {
      id: 12,
      title: "Cardiology Review with Dr. Meera",
      hcp_name: "Dr. Meera",
      interaction_type: "Virtual Meeting",
      interaction_date: "2026-12-19",
      interaction_time: "14:00:00",
      attendees: ["Dr. Meera"],
      topics_discussed: "Trial outcomes",
      materials_shared: ["Deck"],
      samples_distributed: null,
      hcp_sentiment: "Positive",
      outcomes: "Agreed to next review.",
      follow_up_actions: null,
      ai_summary: "Positive cardiology review.",
      created_at: "2026-12-19T08:00:00Z",
      updated_at: "2026-12-19T08:00:00Z",
    };

    mockFetchByRoute({
      "GET /api/v1/interactions": () => mockJsonResponse([savedRecord]),
      "GET /api/v1/interactions/12": () => mockJsonResponse(savedRecord),
    });

    const store = createAppStore();
    render(<App store={store} />);

    const sidebar = await screen.findByRole("navigation", {
      name: "Interaction History",
    });
    const itemBtn = await within(sidebar).findByText(
      "Cardiology Review with Dr. Meera"
    );
    fireEvent.click(itemBtn);

    await waitFor(() => {
      expect(screen.getByLabelText(/HCP Name/i)).toHaveValue("Dr. Meera");
    });
    expect(screen.getByText("Saved #12")).toBeInTheDocument();

    fireEvent.click(within(sidebar).getByRole("button", { name: "+ New" }));
    expect(screen.getByLabelText(/HCP Name/i)).toHaveValue("");
    expect(screen.getByText("Draft · Unsaved")).toBeInTheDocument();
    expect(
      within(sidebar).getByText("Cardiology Review with Dr. Meera")
    ).toBeInTheDocument();
  });

  it("shows Admin Login gate with crm_password when unauthenticated and allows sign-in + logout", async () => {
    mockFetchByRoute({
      "GET /api/v1/auth/session": () =>
        mockJsonResponse({ detail: "Authentication required." }, { ok: false, status: 401 }),
      "POST /api/v1/auth/login": () =>
        mockJsonResponse({
          authenticated: true,
          expires_at: new Date(Date.now() + 30 * 60 * 1000).toISOString(),
          expires_in_seconds: 1800,
        }),
    });

    const store = createAppStore();
    render(<App store={store} />);

    const passwordInput = await screen.findByLabelText(/crm_password/i);
    fireEvent.change(passwordInput, { target: { value: "secret-pass" } });
    fireEvent.click(screen.getByRole("button", { name: "Sign In" }));

    expect(
      await screen.findByRole("region", { name: "HCP Interaction Form" })
    ).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Logout" }));
    expect(await screen.findByLabelText(/crm_password/i)).toBeInTheDocument();
  });
});
