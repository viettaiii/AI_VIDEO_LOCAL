export interface Channel {
  id: string;
  name: string;
  description: string;
  audience: string;
  platforms: string[];
  content_pillars: string[];
  visual_style: string;
  publishing_settings: string;
  notes: string;
  created_at: string;
  updated_at: string;
}

export interface Scene {
  id: string;
  position: number;
  title: string;
  duration_seconds: number;
  image_asset_id: string | null;
  voice_asset_id: string | null;
  subtitle_text: string;
  review_status: "draft" | "approved" | "rejected";
  review_note: string;
  revision: number;
}

export interface Asset {
  id: string;
  kind: "image" | "audio" | "video";
  original_name: string;
  size_bytes: number;
  duration_seconds: number | null;
  width: number | null;
  height: number | null;
  created_at: string;
  missing: boolean;
}

export interface Project {
  id: string;
  channel_id: string;
  name: string;
  description: string;
  aspect_ratio: "9:16" | "16:9" | "1:1";
  width: number;
  height: number;
  fps: number;
  image_fit: "contain" | "cover";
  transition: "none" | "fade";
  transition_duration: number;
  subtitles_enabled: boolean;
  music_asset_id: string | null;
  music_volume: number;
  publish_title: string;
  publish_caption: string;
  publish_hashtags: string[];
  created_at: string;
  updated_at: string;
}

export interface QcResult {
  passed: boolean;
  checks: { key: string; label: string; ok: boolean; detail: string }[];
}

export interface Overlay {
  id: string;
  asset_id: string;
  x: number;
  y: number;
  width: number;
  height: number;
  start_seconds: number;
  end_seconds: number;
  opacity: number;
}

export interface SoundEffect {
  id: string;
  asset_id: string;
  start_seconds: number;
  duration_seconds: number | null;
  volume: number;
}

export interface ProjectDetail extends Project {
  scenes: Scene[];
  assets: Asset[];
  overlays: Overlay[];
  sound_effects: SoundEffect[];
}

export type TaskStatus = "PENDING" | "RUNNING" | "COMPLETED" | "FAILED" | "CANCELLED";

export interface Task {
  id: string;
  task_type: string;
  project_id: string;
  status: TaskStatus;
  progress: number;
  current_step: string;
  message: string;
  error: string | null;
  output_relative_path: string | null;
  settings_snapshot: Record<string, unknown>;
  created_at: string;
  started_at: string | null;
  completed_at: string | null;
}

export interface Health {
  status: string;
  version: string;
  database: string;
  media_tools: { available: boolean; ffmpeg?: string; ffprobe?: string; error?: string };
}

export interface SystemInfo {
  workspace_root: string;
  disk_free_gb: number;
  disk_total_gb: number;
  media_tools: Health["media_tools"];
}

export const isActive = (t: Pick<Task, "status">) => t.status === "PENDING" || t.status === "RUNNING";
