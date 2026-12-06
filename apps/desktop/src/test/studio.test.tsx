import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { mockBackend, renderApp } from "./helpers";

const char = (over: object) => ({
  id: "c1", channel_id: "ch1", code: "ua_hay_male_01", display_name: "Nam 01", role: "r", gender: "male", age_range: "",
  description: "", personality: "Ngây ngô", appearance: "", outfit: "Hoodie cam", voice_profile: "", behavior: "",
  facial_expressions: "", body_language: "", positive_traits: [], flaws: [], catchphrases: [], prompt_template: "p",
  negative_prompt: "n", version: 1, approval_status: "draft", archived_at: null, references: [], ...over,
});

describe("studio", () => {
  it("loads the starter data from the Creative Studio page", async () => {
    const calls = mockBackend((c) => {
      if (c.path === "/api/channels") return { body: [] };
      if (c.path === "/api/studio/seed/ua-hay") return { body: { channel_id: "ch1", series_id: "s1", pilot_episode_id: "e1", created: {} } };
    });
    renderApp("/studio");
    await userEvent.click(await screen.findByRole("button", { name: /Load ỦA, HAY! starter data/ }));
    await waitFor(() => expect(calls.some((c) => c.path === "/api/studio/seed/ua-hay" && c.method === "POST")).toBe(true));
  });

  it("character cannot be approved until a reference image is approved", async () => {
    mockBackend((c) => {
      if (c.path === "/api/channels/ch1") return { body: { id: "ch1", name: "ỦA, HAY!", tagline: "" } };
      if (c.path === "/api/channels/ch1/characters") return { body: [char({})] };
    });
    renderApp("/studio/ch1/characters");
    const card = await screen.findByTestId("character-ua_hay_male_01");
    expect(within(card).getByRole("button", { name: "Approve character" })).toBeDisabled();
    expect(within(card).getByText(/No reference yet/)).toBeInTheDocument();
  });
});

describe("export tools", () => {
  const project = {
    id: "p1", channel_id: "ch1", name: "Pilot", description: "", aspect_ratio: "9:16", width: 360, height: 640, fps: 30,
    image_fit: "contain", transition: "none", transition_duration: 0.5, subtitles_enabled: true, music_asset_id: null,
    music_volume: 0.25, publish_title: "", publish_caption: "", publish_hashtags: [], created_at: "", updated_at: "",
    scenes: [], assets: [], overlays: [], sound_effects: [],
  };

  it("applies the vertical short preset and saves publish info as a list of hashtags", async () => {
    const calls = mockBackend((c) => {
      if (c.path === "/api/projects/p1" && c.method === "GET") return { body: project };
      if (c.path === "/api/projects/p1/apply-preset") return { body: project };
      if (c.path === "/api/projects/p1" && c.method === "PATCH") return { body: project };
      if (c.path.startsWith("/api/tasks")) return { body: [] };
    });
    renderApp("/projects/p1");
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: /Vertical short preset/ }));
    await waitFor(() => expect(calls.find((c) => c.path.endsWith("/apply-preset"))?.body).toEqual({ preset: "vertical_short" }));
    await user.type(screen.getByLabelText("Hashtags (space separated)"), "uahay, xomuahay");
    await user.click(screen.getByRole("button", { name: "Save publish info" }));
    await waitFor(() => expect(calls.find((c) => c.method === "PATCH")?.body).toMatchObject({ publish_hashtags: ["uahay", "xomuahay"] }));
  });

  it("shows the quality check of a completed render", async () => {
    const task = { id: "t1", project_id: "p1", status: "COMPLETED", progress: 100, current_step: "Done", message: "", error: null,
      output_relative_path: "projects/p1/renders/t1.mp4", settings_snapshot: {}, created_at: "", started_at: "", completed_at: "" };
    mockBackend((c) => {
      if (c.path === "/api/tasks/t1") return { body: task };
      if (c.path === "/api/tasks/t1/qc") return { body: { passed: false, checks: [{ key: "size", label: "Resolution matches project", ok: false, detail: "1x1" }] } };
    });
    renderApp("/tasks/t1");
    const panel = await screen.findByTestId("qc-panel");
    expect(within(panel).getByText(/found problems/)).toBeInTheDocument();
    expect(within(panel).getByText(/Resolution matches project/)).toBeInTheDocument();
  });
});
