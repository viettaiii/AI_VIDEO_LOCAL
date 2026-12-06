import { useQuery } from "@tanstack/react-query";
import { API_URL, ApiError, useApiMutation } from "./api";
import type {
  Brand, ChannelFull, Character, ChecklistItem, EpScene, EpisodeDetail, Episode, Location, Overview, PlatformAccount,
  Pillar, Reference, Relationship, Series, Shot, DialogueLine,
} from "./studio-types";

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API_URL}${path}`, init);
  } catch {
    throw new ApiError("Cannot reach the backend. Is it running on " + API_URL + "?", 0);
  }
  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const b = await res.json();
      if (typeof b.message === "string") message = b.message;
      else if (Array.isArray(b.detail)) message = b.detail.map((d: { msg: string }) => d.msg).join("; ");
    } catch { /* non-JSON */ }
    throw new ApiError(message, res.status);
  }
  return res.status === 204 ? (undefined as T) : ((await res.json()) as T);
}
const j = (method: string, body?: unknown): RequestInit => ({
  method, headers: { "Content-Type": "application/json" }, body: body === undefined ? undefined : JSON.stringify(body),
});
type Body = Record<string, unknown>;

export interface ImportPreview { title: string; scene_count: number; total_seconds: number; warnings: string[] }
export interface ScenePrompts { image_prompt: string; motion_prompt: string }

export const studioApi = {
  seedUaHay: () => req<{ channel_id: string; series_id: string; pilot_episode_id: string; created: Record<string, number> }>("/api/studio/seed/ua-hay", j("POST")),
  channel: (id: string) => req<ChannelFull>(`/api/channels/${id}`),
  updateChannel: (id: string, b: Body) => req<ChannelFull>(`/api/channels/${id}`, j("PATCH", b)),
  archiveChannel: (id: string) => req<unknown>(`/api/channels/${id}/archive`, j("POST")),
  overview: (id: string) => req<Overview>(`/api/channels/${id}/overview`),
  brand: (id: string) => req<Brand>(`/api/channels/${id}/brand`),
  saveBrand: (id: string, b: Body) => req<Brand>(`/api/channels/${id}/brand`, j("PUT", b)),
  brandVersions: (id: string) => req<Brand[]>(`/api/channels/${id}/brand/versions`),
  pillars: (id: string) => req<Pillar[]>(`/api/channels/${id}/pillars`),
  createPillar: (id: string, b: Body) => req<Pillar>(`/api/channels/${id}/pillars`, j("POST", b)),
  updatePillar: (pid: string, b: Body) => req<Pillar>(`/api/pillars/${pid}`, j("PATCH", b)),
  archivePillar: (pid: string) => req<Pillar>(`/api/pillars/${pid}/archive`, j("POST")),
  accounts: (id: string) => req<PlatformAccount[]>(`/api/channels/${id}/platform-accounts`),
  createAccount: (id: string, b: Body) => req<PlatformAccount>(`/api/channels/${id}/platform-accounts`, j("POST", b)),
  updateAccount: (aid: string, b: Body) => req<PlatformAccount>(`/api/platform-accounts/${aid}`, j("PATCH", b)),
  deleteAccount: (aid: string) => req<void>(`/api/platform-accounts/${aid}`, { method: "DELETE" }),
  seriesList: (id: string) => req<Series[]>(`/api/channels/${id}/series`),
  createSeries: (id: string, b: Body) => req<Series>(`/api/channels/${id}/series`, j("POST", b)),
  updateSeries: (sid: string, b: Body) => req<Series>(`/api/series/${sid}`, j("PATCH", b)),
  archiveSeries: (sid: string) => req<Series>(`/api/series/${sid}/archive`, j("POST")),
  characters: (id: string) => req<Character[]>(`/api/channels/${id}/characters`),
  createCharacter: (id: string, b: Body) => req<Character>(`/api/channels/${id}/characters`, j("POST", b)),
  updateCharacter: (cid: string, b: Body) => req<Character>(`/api/characters/${cid}`, j("PATCH", b)),
  archiveCharacter: (cid: string) => req<Character>(`/api/characters/${cid}/archive`, j("POST")),
  relationships: (id: string) => req<Relationship[]>(`/api/channels/${id}/relationships`),
  createRelationship: (id: string, b: Body) => req<Relationship>(`/api/channels/${id}/relationships`, j("POST", b)),
  updateRelationship: (rid: string, b: Body) => req<Relationship>(`/api/relationships/${rid}`, j("PATCH", b)),
  deleteRelationship: (rid: string) => req<void>(`/api/relationships/${rid}`, { method: "DELETE" }),
  uploadReference: (cid: string, file: File, kind: string, label: string) => {
    const fd = new FormData();
    fd.append("file", file); fd.append("kind", kind); fd.append("label", label);
    return req<Reference>(`/api/characters/${cid}/references`, { method: "POST", body: fd });
  },
  updateReference: (rid: string, b: Body) => req<Reference>(`/api/references/${rid}`, j("PATCH", b)),
  deleteReference: (rid: string) => req<void>(`/api/references/${rid}`, { method: "DELETE" }),
  referenceUrl: (rid: string) => `${API_URL}/api/references/${rid}/content`,
  locations: (id: string) => req<Location[]>(`/api/channels/${id}/locations`),
  createLocation: (id: string, b: Body) => req<Location>(`/api/channels/${id}/locations`, j("POST", b)),
  updateLocation: (lid: string, b: Body) => req<Location>(`/api/locations/${lid}`, j("PATCH", b)),
  archiveLocation: (lid: string) => req<Location>(`/api/locations/${lid}/archive`, j("POST")),
  episodes: (id: string) => req<Episode[]>(`/api/channels/${id}/episodes`),
  createEpisode: (id: string, b: Body) => req<EpisodeDetail>(`/api/channels/${id}/episodes`, j("POST", b)),
  episode: (eid: string) => req<EpisodeDetail>(`/api/episodes/${eid}`),
  updateEpisode: (eid: string, b: Body) => req<EpisodeDetail>(`/api/episodes/${eid}`, j("PATCH", b)),
  archiveEpisode: (eid: string) => req<EpisodeDetail>(`/api/episodes/${eid}/archive`, j("POST")),
  setStatus: (eid: string, status: string, note = "") => req<EpisodeDetail>(`/api/episodes/${eid}/status`, j("POST", { status, note })),
  saveScript: (eid: string, script: string) => req<EpisodeDetail>(`/api/episodes/${eid}/script`, j("PUT", { script })),
  checklist: (eid: string) => req<ChecklistItem[]>(`/api/episodes/${eid}/checklist`),
  createVideoProject: (eid: string) => req<EpisodeDetail>(`/api/episodes/${eid}/video-project`, j("POST")),
  createEpScene: (eid: string, b: Body) => req<EpScene>(`/api/episodes/${eid}/scenes`, j("POST", b)),
  updateEpScene: (sid: string, b: Body) => req<EpScene>(`/api/episode-scenes/${sid}`, j("PATCH", b)),
  deleteEpScene: (sid: string) => req<void>(`/api/episode-scenes/${sid}`, { method: "DELETE" }),
  saveStoryboard: (sid: string, storyboard: string, shots: Shot[]) => req<EpScene>(`/api/episode-scenes/${sid}/storyboard`, j("PUT", { storyboard, shots })),
  episodePrompt: (cid: string, b: { topic: string; target_seconds: number; shot_count: number }) =>
    req<{ prompt: string }>(`/api/channels/${cid}/episode-prompt`, j("POST", b)),
  importPreview: (cid: string, text: string) => req<ImportPreview>(`/api/channels/${cid}/episodes/import-preview`, j("POST", { text })),
  importEpisode: (cid: string, text: string, series_id: string) =>
    req<{ episode_id: string; warnings: string[] }>(`/api/channels/${cid}/episodes/import`, j("POST", { text, series_id })),
  scenePrompts: (sid: string) => req<ScenePrompts>(`/api/episode-scenes/${sid}/prompts`),
  voiceScript: (eid: string) => req<{ text: string }>(`/api/episodes/${eid}/voice-script`),
  saveDialogue: (sid: string, lines: Omit<DialogueLine, "id" | "position">[]) => req<EpScene>(`/api/episode-scenes/${sid}/dialogue`, j("PUT", { lines })),
};

const useQ = <T,>(key: unknown[], fn: () => Promise<T>) => useQuery({ queryKey: key, queryFn: fn });
export const useChannelFull = (id: string) => useQ(["channel", id], () => studioApi.channel(id));
export const useOverview = (id: string) => useQ(["overview", id], () => studioApi.overview(id));
export const useBrand = (id: string) => useQ(["brand", id], () => studioApi.brand(id));
export const useBrandVersions = (id: string) => useQ(["brand-versions", id], () => studioApi.brandVersions(id));
export const usePillars = (id: string) => useQ(["pillars", id], () => studioApi.pillars(id));
export const useSeriesList = (id: string) => useQ(["series", id], () => studioApi.seriesList(id));
export const useCharacters = (id: string) => useQ(["characters", id], () => studioApi.characters(id));
export const useRelationships = (id: string) => useQ(["relationships", id], () => studioApi.relationships(id));
export const useLocations = (id: string) => useQ(["locations", id], () => studioApi.locations(id));
export const useEpisodes = (id: string) => useQ(["episodes", id], () => studioApi.episodes(id));
export const useEpisode = (eid: string) => useQ(["episode", eid], () => studioApi.episode(eid));
export const useChecklist = (eid: string) => useQ(["checklist", eid], () => studioApi.checklist(eid));

/** Mutation that invalidates the given query keys (re-export for page authors). */
export { useApiMutation };
