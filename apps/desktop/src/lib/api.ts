import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { Asset, Channel, Health, Overlay, Project, ProjectDetail, QcResult, Scene, SoundEffect, SystemInfo, Task } from "./types";
import { isActive } from "./types";

declare global {
  interface Window {
    /** Injected by the Tauri shell (initialization script) with the sidecar's dynamically chosen port. */
    __LACS_API_URL__?: string;
  }
}

export const API_URL: string =
  (typeof window !== "undefined" ? window.__LACS_API_URL__ : undefined) ??
  import.meta.env.VITE_API_URL ??
  "http://127.0.0.1:8765";

export class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
  ) {
    super(message);
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API_URL}${path}`, init);
  } catch {
    throw new ApiError("Cannot reach the backend. Is it running on " + API_URL + "?", 0);
  }
  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (typeof body.message === "string") message = body.message;
      else if (Array.isArray(body.detail)) message = body.detail.map((d: { msg: string }) => d.msg).join("; ");
    } catch {
      /* non-JSON error body */
    }
    throw new ApiError(message, res.status);
  }
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

const json = (method: string, body?: unknown): RequestInit => ({
  method,
  headers: { "Content-Type": "application/json" },
  body: body === undefined ? undefined : JSON.stringify(body),
});

export const api = {
  health: () => request<Health>("/api/health"),
  system: () => request<SystemInfo>("/api/system"),
  settings: () => request<Record<string, string>>("/api/settings"),
  putSetting: (key: string, value: string) => request(`/api/settings/${key}`, json("PUT", { value })),
  channels: () => request<Channel[]>("/api/channels"),
  createChannel: (b: Partial<Channel>) => request<Channel>("/api/channels", json("POST", b)),
  updateChannel: (id: string, b: Partial<Channel>) => request<Channel>(`/api/channels/${id}`, json("PATCH", b)),
  deleteChannel: (id: string) => request<void>(`/api/channels/${id}`, { method: "DELETE" }),
  projects: () => request<Project[]>("/api/projects"),
  project: (id: string) => request<ProjectDetail>(`/api/projects/${id}`),
  createProject: (b: Record<string, unknown>) => request<Project>("/api/projects", json("POST", b)),
  updateProject: (id: string, b: Record<string, unknown>) =>
    request<ProjectDetail>(`/api/projects/${id}`, json("PATCH", b)),
  deleteProject: (id: string) => request<void>(`/api/projects/${id}`, { method: "DELETE" }),
  createScene: (pid: string, b: Record<string, unknown>) =>
    request<Scene>(`/api/projects/${pid}/scenes`, json("POST", b)),
  reviewScene: (pid: string, sid: string, b: { status: "draft" | "approved" | "rejected"; note?: string }) =>
    request<Scene>(`/api/projects/${pid}/scenes/${sid}/review`, json("POST", b)),
  updateScene: (pid: string, sid: string, b: Record<string, unknown>) =>
    request<Scene>(`/api/projects/${pid}/scenes/${sid}`, json("PATCH", b)),
  deleteScene: (pid: string, sid: string) =>
    request<void>(`/api/projects/${pid}/scenes/${sid}`, { method: "DELETE" }),
  createOverlay: (pid: string, b: Record<string, unknown>) => request<Overlay>(`/api/projects/${pid}/overlays`, json("POST", b)),
  updateOverlay: (pid: string, id: string, b: Record<string, unknown>) =>
    request<Overlay>(`/api/projects/${pid}/overlays/${id}`, json("PATCH", b)),
  deleteOverlay: (pid: string, id: string) => request<void>(`/api/projects/${pid}/overlays/${id}`, { method: "DELETE" }),
  createSfx: (pid: string, b: Record<string, unknown>) => request<SoundEffect>(`/api/projects/${pid}/sound-effects`, json("POST", b)),
  updateSfx: (pid: string, id: string, b: Record<string, unknown>) =>
    request<SoundEffect>(`/api/projects/${pid}/sound-effects/${id}`, json("PATCH", b)),
  deleteSfx: (pid: string, id: string) => request<void>(`/api/projects/${pid}/sound-effects/${id}`, { method: "DELETE" }),
  uploadAsset: (pid: string, file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return request<Asset>(`/api/projects/${pid}/assets`, { method: "POST", body: fd });
  },
  deleteAsset: (pid: string, aid: string) =>
    request<void>(`/api/projects/${pid}/assets/${aid}`, { method: "DELETE" }),
  assetUrl: (pid: string, aid: string) => `${API_URL}/api/projects/${pid}/assets/${aid}/content`,
  startRender: (pid: string, requireApproved = false) =>
    request<Task>(`/api/projects/${pid}/render${requireApproved ? "?require_approved=true" : ""}`, { method: "POST" }),
  tasks: (projectId?: string) => request<Task[]>(`/api/tasks${projectId ? `?project_id=${projectId}` : ""}`),
  task: (id: string) => request<Task>(`/api/tasks/${id}`),
  cancelTask: (id: string) => request<Task>(`/api/tasks/${id}/cancel`, { method: "POST" }),
  applyPreset: (pid: string, preset: string) => request<Project>(`/api/projects/${pid}/apply-preset`, json("POST", { preset })),
  taskQc: (id: string) => request<QcResult>(`/api/tasks/${id}/qc`),
  metadataUrl: (id: string) => `${API_URL}/api/tasks/${id}/metadata`,
  downloadUrl: (id: string) => `${API_URL}/api/tasks/${id}/download`,
};

// ---- query hooks --------------------------------------------------------------
export const useHealth = () => useQuery({ queryKey: ["health"], queryFn: api.health, retry: false, refetchInterval: 15000 });
export const useSystem = () => useQuery({ queryKey: ["system"], queryFn: api.system });
export const useSettings = () => useQuery({ queryKey: ["settings"], queryFn: api.settings });
export const useChannels = () => useQuery({ queryKey: ["channels"], queryFn: api.channels });
export const useProjects = () => useQuery({ queryKey: ["projects"], queryFn: api.projects });
export const useProject = (id: string) => useQuery({ queryKey: ["project", id], queryFn: () => api.project(id) });
export const useTasks = (projectId?: string) =>
  useQuery({
    queryKey: ["tasks", projectId ?? "all"],
    queryFn: () => api.tasks(projectId),
    refetchInterval: (q) => (q.state.data?.some(isActive) ? 1000 : false),
  });
export const useTask = (id: string) =>
  useQuery({
    queryKey: ["task", id],
    queryFn: () => api.task(id),
    refetchInterval: (q) => (q.state.data && isActive(q.state.data) ? 1000 : false),
  });

/** Mutation helper that invalidates query keys on success. */
export function useApiMutation<A, R>(fn: (arg: A) => Promise<R>, invalidate: unknown[][]) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: () => Promise.all(invalidate.map((queryKey) => qc.invalidateQueries({ queryKey }))),
  });
}
