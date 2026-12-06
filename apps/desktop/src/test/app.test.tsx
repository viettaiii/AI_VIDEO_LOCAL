import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi, afterEach } from "vitest";
import { channel, mockBackend, project, renderApp, task } from "./helpers";

afterEach(() => vi.unstubAllGlobals());

describe("app shell", () => {
  it("starts on the dashboard and shows empty states", async () => {
    mockBackend((c) => {
      if (c.path === "/api/channels" || c.path === "/api/projects" || c.path.startsWith("/api/tasks")) return { body: [] };
    });
    renderApp();
    expect(await screen.findByRole("heading", { name: "Dashboard" })).toBeInTheDocument();
    expect(await screen.findByText("No projects yet")).toBeInTheDocument();
    expect(await screen.findByText("Backend connected")).toBeInTheDocument();
  });

  it("navigates between pages and labels unbuilt modules as planned", async () => {
    mockBackend((c) => (["/api/channels", "/api/projects"].includes(c.path) || c.path.startsWith("/api/tasks") ? { body: [] } : undefined));
    renderApp();
    const user = userEvent.setup();
    await user.click(await screen.findByRole("link", { name: "Channels" }));
    expect(await screen.findByRole("heading", { name: "Channels" })).toBeInTheDocument();
    await user.click(screen.getByRole("link", { name: /Characters/ }));
    expect(await screen.findByText(/Planned — not implemented yet/)).toBeInTheDocument();
  });

  it("warns when the backend is unreachable", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => { throw new TypeError("network"); }));
    renderApp("/channels");
    expect(await screen.findByText(/Cannot reach the backend/, { selector: "div[role=alert]" })).toBeInTheDocument();
  });
});

describe("channels", () => {
  it("validates the form and creates a channel", async () => {
    let created = false;
    const calls = mockBackend((c) => {
      if (c.path === "/api/channels" && c.method === "POST") { created = true; return { status: 201, body: { ...channel, name: c.body && (c.body as { name: string }).name } }; }
      if (c.path === "/api/channels") return { body: created ? [channel] : [] };
    });
    renderApp("/channels");
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "Create your first channel" }));
    await user.click(screen.getByRole("button", { name: "Create channel" }));
    expect(await screen.findByText("Name is required")).toBeInTheDocument();
    expect(calls.some((c) => c.method === "POST")).toBe(false);

    await user.type(screen.getByLabelText("Name"), "ỦA, HAY!");
    await user.type(screen.getByLabelText(/Platforms/), "tiktok, youtube");
    await user.click(screen.getByRole("button", { name: "Create channel" }));
    await waitFor(() => expect(calls.some((c) => c.method === "POST")).toBe(true));
    const post = calls.find((c) => c.method === "POST")!;
    expect(post.body).toMatchObject({ name: "ỦA, HAY!", platforms: ["tiktok", "youtube"] });
    expect(await screen.findByText("Channel created")).toBeInTheDocument();
  });
});

describe("projects", () => {
  it("requires name and channel, then creates a project", async () => {
    const calls = mockBackend((c) => {
      if (c.path === "/api/channels") return { body: [channel] };
      if (c.path === "/api/settings") return { body: {} };
      if (c.path === "/api/projects" && c.method === "POST") return { status: 201, body: project };
      if (c.path === "/api/projects") return { body: [] };
      if (c.path === "/api/projects/p1") return { body: { ...project, scenes: [], assets: [], overlays: [], sound_effects: [] } };
      if (c.path.startsWith("/api/tasks")) return { body: [] };
    });
    renderApp("/projects");
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "New project" }));
    await user.click(await screen.findByRole("button", { name: "Create project" }));
    expect(await screen.findByText("Name is required")).toBeInTheDocument();
    expect(await screen.findByText("Choose a channel")).toBeInTheDocument();

    await user.type(screen.getByLabelText("Project name"), "Demo");
    await user.selectOptions(screen.getByLabelText("Channel"), "c1");
    await user.selectOptions(screen.getByLabelText("Aspect ratio"), "16:9");
    await user.click(screen.getByRole("button", { name: "Create project" }));
    await waitFor(() => expect(calls.find((c) => c.method === "POST")).toBeDefined());
    expect(calls.find((c) => c.method === "POST")!.body).toMatchObject({ name: "Demo", channel_id: "c1", aspect_ratio: "16:9" });
    expect(await screen.findByRole("heading", { name: "Demo" })).toBeInTheDocument(); // navigated to the editor
  });
});

describe("project editor", () => {
  const detail = {
    ...project,
    overlays: [],
    sound_effects: [],
    scenes: [{ id: "s1", position: 0, title: "Intro", duration_seconds: 3, image_asset_id: "a1", voice_asset_id: "a2", subtitle_text: "Xin chào", review_status: "draft", review_note: "", revision: 1 }],
    assets: [
      { id: "a1", kind: "image", original_name: "red.png", size_bytes: 1000, duration_seconds: null, width: 320, height: 240, created_at: "", missing: false },
      { id: "a2", kind: "audio", original_name: "voice.wav", size_bytes: 5000, duration_seconds: 4.26, width: null, height: null, created_at: "", missing: false },
    ],
  };

  const setup = () =>
    mockBackend((c) => {
      if (c.path === "/api/projects/p1" && c.method === "GET") return { body: detail };
      if (c.path === "/api/projects/p1/scenes/s1" && c.method === "PATCH") return { body: { ...detail.scenes[0], ...(c.body as object) } };
      if (c.path === "/api/projects/p1/scenes" && c.method === "POST") return { status: 201, body: {} };
      if (c.path === "/api/projects/p1/scenes/s1/review") return { body: { ...detail.scenes[0], review_status: (c.body as { status: string }).status } };
      if (c.path.startsWith("/api/projects/p1/render")) return { status: 202, body: task };
      if (c.path === `/api/tasks/${task.id}`) return { body: task };
      if (c.path.startsWith("/api/tasks")) return { body: [] };
    });

  it("loads persisted scene data, validates duration, and saves edits", async () => {
    const calls = setup();
    renderApp("/projects/p1");
    const user = userEvent.setup();
    const card = await screen.findByTestId("scene-0");
    const duration = within(card).getByLabelText("Duration (seconds)");
    expect(duration).toHaveValue(3);
    expect(within(card).getByLabelText("Subtitle text (V3)")).toHaveValue("Xin chào");

    await user.clear(duration);
    await user.type(duration, "0.1");
    await user.click(within(card).getByRole("button", { name: "Save scene" }));
    expect(await within(card).findByText("Minimum 0.5 s")).toBeInTheDocument();
    expect(calls.some((c) => c.method === "PATCH")).toBe(false);

    await user.clear(duration);
    await user.type(duration, "5");
    await user.click(within(card).getByRole("button", { name: "Save scene" }));
    await waitFor(() => expect(calls.some((c) => c.method === "PATCH")).toBe(true));
    expect(calls.find((c) => c.method === "PATCH")!.body).toMatchObject({ duration_seconds: 5, image_asset_id: "a1", voice_asset_id: "a2" });
  });

  it("'Match' copies the voice duration into the scene", async () => {
    setup();
    renderApp("/projects/p1");
    const user = userEvent.setup();
    const card = await screen.findByTestId("scene-0");
    await user.click(within(card).getByRole("button", { name: "Match" }));
    expect(within(card).getByLabelText("Duration (seconds)")).toHaveValue(4.3);
  });

  it("validates render settings", async () => {
    setup();
    renderApp("/projects/p1");
    const user = userEvent.setup();
    const fps = await screen.findByLabelText("FPS");
    await user.clear(fps);
    await user.type(fps, "120");
    await user.click(screen.getByRole("button", { name: "Save settings" }));
    expect(await screen.findByText("Max 60")).toBeInTheDocument();
  });

  it("approves a shot via the review endpoint and gates approved-only rendering", async () => {
    const calls = setup();
    renderApp("/projects/p1");
    const user = userEvent.setup();
    const card = await screen.findByTestId("scene-0");
    expect(within(card).getByTestId("shot-status-0")).toHaveTextContent("draft");
    expect(screen.getByRole("button", { name: "Render approved only" })).toBeDisabled();
    await user.click(within(card).getByRole("button", { name: "Approve shot" }));
    await waitFor(() => expect(calls.find((c) => c.path.endsWith("/review"))?.body).toMatchObject({ status: "approved" }));
    expect(calls.find((c) => c.path.endsWith("/review"))?.contentType).toBe("application/json"); // FastAPI rejects JSON sent without it
  });

  it("starts a render and opens the task page", async () => {
    const calls = setup();
    renderApp("/projects/p1");
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "Render MP4" }));
    await waitFor(() => expect(calls.some((c) => c.path === "/api/projects/p1/render" && c.method === "POST")).toBe(true));
    expect(await screen.findByRole("progressbar")).toHaveAttribute("aria-valuenow", "42");
  });
});

describe("render task page", () => {
  it("shows progress while running", async () => {
    mockBackend((c) => (c.path === "/api/tasks/t1" ? { body: task } : undefined));
    renderApp("/tasks/t1");
    const bar = await screen.findByRole("progressbar");
    expect(bar).toHaveAttribute("aria-valuenow", "42");
    expect(screen.getByText("RUNNING")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Cancel render" })).toBeInTheDocument();
  });

  it("shows the error when rendering failed", async () => {
    mockBackend((c) => (c.path === "/api/tasks/t1" ? { body: { ...task, status: "FAILED", error: "FFmpeg failed: boom" } } : undefined));
    renderApp("/tasks/t1");
    expect(await screen.findByText("FFmpeg failed: boom")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Cancel render" })).not.toBeInTheDocument();
  });

  it("offers the download when completed", async () => {
    mockBackend((c) => (c.path === "/api/tasks/t1" ? { body: { ...task, status: "COMPLETED", progress: 100, output_relative_path: "projects/p1/renders/x.mp4" } } : undefined));
    renderApp("/tasks/t1");
    expect(await screen.findByText("Export complete")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Download MP4" })).toBeInTheDocument();
  });
});
