import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { vi } from "vitest";
import { AppRoutes } from "@/App";

export interface Call {
  method: string;
  path: string;
  body: unknown;
  contentType?: string;
}

type Handler = (call: Call) => { status?: number; body?: unknown } | undefined;

/** Replaces global fetch with an in-memory fake backend. Returns the recorded calls. */
export function mockBackend(handler: Handler): Call[] {
  const calls: Call[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init?: RequestInit) => {
      const path = url.replace(/^https?:\/\/[^/]+/, "");
      const method = init?.method ?? "GET";
      let body: unknown = undefined;
      if (typeof init?.body === "string") body = JSON.parse(init.body);
      const call: Call = { method, path, body, contentType: new Headers(init?.headers).get("content-type") ?? undefined };
      calls.push(call);
      const base: { status?: number; body?: unknown } | undefined = path.startsWith("/api/health")
        ? { body: { status: "ok", version: "0.1.0", database: "ok", media_tools: { available: true } } }
        : undefined;
      const res = handler(call) ?? base ?? { status: 404, body: { message: `no mock for ${method} ${path}` } };
      const status = res.status ?? 200;
      return new Response(status === 204 ? null : JSON.stringify(res.body ?? {}), {
        status,
        headers: { "Content-Type": "application/json" },
      });
    }),
  );
  return calls;
}

export function renderApp(route = "/") {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false, staleTime: 0 } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[route]}>
        <AppRoutes />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

export const channel = {
  id: "c1", name: "ỦA, HAY!", description: "", audience: "", platforms: [], content_pillars: [],
  visual_style: "", publishing_settings: "", notes: "", created_at: "2026-01-01T00:00:00Z", updated_at: "2026-01-01T00:00:00Z",
};

export const project = {
  id: "p1", channel_id: "c1", name: "Demo", description: "", aspect_ratio: "9:16", width: 1080, height: 1920, fps: 30,
  image_fit: "contain", transition: "none", transition_duration: 0.5, subtitles_enabled: true, music_asset_id: null,
  music_volume: 0.25, publish_title: "", publish_caption: "", publish_hashtags: [], created_at: "2026-01-01T00:00:00Z", updated_at: "2026-01-01T00:00:00Z",
};

export const task = {
  id: "t1234567-aaaa", task_type: "render", project_id: "p1", status: "RUNNING", progress: 42, current_step: "Encoding",
  message: "", error: null, output_relative_path: null, settings_snapshot: { width: 1080 },
  created_at: "2026-01-01T00:00:00Z", started_at: "2026-01-01T00:00:01Z", completed_at: null,
};
