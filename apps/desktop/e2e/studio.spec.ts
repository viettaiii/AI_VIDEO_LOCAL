import { execFile } from "node:child_process";
import { join } from "node:path";
import { promisify } from "node:util";
import { expect, test, type Page } from "@playwright/test";

const run = promisify(execFile);
const FIX = join(process.env.LACS_E2E_DIR as string, "fixtures");
const WORKSPACE = join(process.env.LACS_E2E_DIR as string, "workspace");
const API = process.env.LACS_E2E_API as string;

test.describe.configure({ mode: "serial" });

let page: Page;
let projectUrl = "";
let taskId = "";

test.beforeAll(async ({ browser }) => {
  page = await (await browser.newContext()).newPage();
});
test.afterAll(async () => { await page.context().close(); });

test("dashboard shows backend connected", async () => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Dashboard" })).toBeVisible();
  await expect(page.getByText("Backend connected")).toBeVisible();
});

test("create channel", async () => {
  await page.goto("/channels");
  await page.getByRole("button", { name: "Create your first channel" }).click();
  await page.getByLabel("Name", { exact: true }).fill("E2E Channel");
  await page.getByLabel("Description").fill("created by playwright");
  await page.getByRole("button", { name: "Create channel" }).click();
  await expect(page.getByRole("heading", { name: "E2E Channel" })).toBeVisible();
});

test("create project and open it", async () => {
  await page.goto("/projects");
  await page.getByRole("button", { name: "Create a project" }).click();
  await page.getByLabel("Project name").fill("E2E Project");
  await page.getByLabel("Channel", { exact: true }).selectOption({ label: "E2E Channel" });
  await page.getByRole("button", { name: "Create project" }).click();
  await expect(page.getByRole("heading", { name: "E2E Project" })).toBeVisible();
  projectUrl = page.url();
  await expect(page.getByText("No scenes yet")).toBeVisible();
});

test("add two scenes", async () => {
  await page.getByRole("button", { name: "Add scene" }).click();
  await expect(page.getByTestId("scene-0")).toBeVisible();
  await page.getByRole("button", { name: "Add scene" }).click();
  await expect(page.getByTestId("scene-1")).toBeVisible();
});

test("import images and audio", async () => {
  const input = page.getByLabel("Import media files");
  await input.setInputFiles([join(FIX, "red.png"), join(FIX, "blue.png"), join(FIX, "voice.wav"), join(FIX, "sfx.wav")]);
  await expect(page.getByText("Assets (4)")).toBeVisible();
  for (const n of ["red.png", "blue.png", "voice.wav", "sfx.wav"]) {
    await expect(page.locator("div.truncate", { hasText: n })).toBeVisible();
  }
  await expect(page.getByText("320×568").first()).toBeVisible();
});

test("edit and save scenes", async () => {
  const s0 = page.getByTestId("scene-0");
  await s0.getByLabel("Subtitle text (V3)").fill("Hello from E2E");
  await s0.getByLabel("Duration (seconds)").fill("2");
  await s0.getByLabel("Image (V1)").selectOption({ label: "red.png" });
  await s0.getByLabel("Voice (A1)").selectOption({ label: "voice.wav" });
  await s0.getByRole("button", { name: "Save scene" }).click();
  await expect(page.getByText("Scene 1 saved")).toBeVisible();

  const s1 = page.getByTestId("scene-1");
  await s1.getByLabel("Subtitle text (V3)").fill("Second scene");
  await s1.getByLabel("Duration (seconds)").fill("2");
  await s1.getByLabel("Image (V1)").selectOption({ label: "blue.png" });
  await s1.getByRole("button", { name: "Save scene" }).click();
  await expect(page.getByText("Scene 2 saved")).toBeVisible();

  await page.reload();
  await expect(page.getByTestId("scene-0").getByLabel("Subtitle text (V3)")).toHaveValue("Hello from E2E");
  await expect(page.getByTestId("scene-0").getByLabel("Image (V1)").locator("option:checked")).toHaveText("red.png");
  await expect(page.getByTestId("scene-0").getByLabel("Voice (A1)").locator("option:checked")).toHaveText("voice.wav");
});

test("render settings: fade transition and small size", async () => {
  await page.getByLabel("Transition", { exact: true }).selectOption("fade");
  await page.getByLabel("Width", { exact: true }).fill("360");
  await page.getByLabel("Height", { exact: true }).fill("640");
  await page.getByRole("button", { name: "Save settings" }).click();
  await expect(page.getByText("Settings saved")).toBeVisible();
  await expect(page.getByText(/360×640/).first()).toBeVisible();
});

test("add overlay and sound effect via Tracks panel", async () => {
  await page.getByRole("button", { name: "Add overlay" }).click();
  await expect(page.getByRole("form", { name: "Overlay" })).toBeVisible();
  await expect(page.getByText("Overlays — V2 (1)")).toBeVisible();
  await page.getByRole("button", { name: "Add effect" }).click();
  await expect(page.getByRole("form", { name: "Sound effect" })).toBeVisible();
  await expect(page.getByText("Sound effects — A3 (1)")).toBeVisible();
  // pick the sfx file for the effect and save
  const sfx = page.getByRole("form", { name: "Sound effect" });
  await sfx.getByLabel("Audio").selectOption({ label: "sfx.wav" });
  await sfx.getByLabel("Start (s)").fill("0.5");
  await sfx.getByRole("button", { name: "Save effect" }).click();
  await expect(page.getByText("Sound effect saved")).toBeVisible();
});

test("render MP4 and observe task completion", async () => {
  await page.getByRole("button", { name: "Render MP4" }).click();
  await expect(page).toHaveURL(/\/tasks\//);
  taskId = page.url().split("/tasks/")[1];
  await expect(page.getByText(/^\d+%$/).first()).toBeVisible();
  await expect(page.getByText("Export complete")).toBeVisible({ timeout: 120_000 });
  await expect(page.getByText("COMPLETED").first()).toBeVisible();
});

test("preview plays in the project page", async () => {
  await page.goto(projectUrl);
  const preview = page.getByTestId("video-preview");
  await expect(preview).toBeVisible();
  const play = preview.getByRole("button", { name: "Play" });
  await expect(play).toBeEnabled({ timeout: 20_000 });
  await play.click();
  await expect.poll(() => preview.locator("video").evaluate((v: HTMLVideoElement) => v.currentTime), { timeout: 15_000 }).toBeGreaterThan(0.2);
  await expect(preview.getByRole("alert")).toHaveCount(0);
  await expect(preview.getByTestId("clock")).not.toHaveText(/^0:00 \/ /);
});

test("exported MP4 is h264 + aac with expected size and duration", async () => {
  const task = await (await page.request.get(`${API}/api/tasks/${taskId}`)).json();
  expect(task.status).toBe("COMPLETED");
  const file = join(WORKSPACE, task.output_relative_path);
  const { stdout } = await run("ffprobe", ["-v", "error", "-print_format", "json", "-show_streams", "-show_format", file]);
  const info = JSON.parse(stdout);
  const v = info.streams.find((s: { codec_type: string }) => s.codec_type === "video");
  const a = info.streams.find((s: { codec_type: string }) => s.codec_type === "audio");
  expect(v.codec_name).toBe("h264");
  expect(a.codec_name).toBe("aac");
  expect(v.width).toBe(360);
  expect(v.height).toBe(640);
  const dur = Number(info.format.duration);
  expect(dur).toBeGreaterThan(3);
  expect(dur).toBeLessThan(4.6);
});

test("render is disabled for a project with zero scenes", async () => {
  await page.goto("/projects");
  await page.getByRole("button", { name: "New project" }).click();
  await page.getByLabel("Project name").fill("Empty Project");
  await page.getByLabel("Channel", { exact: true }).selectOption({ label: "E2E Channel" });
  await page.getByRole("button", { name: "Create project" }).click();
  await expect(page.getByRole("heading", { name: "Empty Project" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Render MP4" })).toBeDisabled();
  await expect(page.getByText("Add a scene to enable rendering.")).toBeVisible();
});
