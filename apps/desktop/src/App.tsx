import { Route, Routes } from "react-router-dom";
import { Layout } from "./components/Layout";
import { ChannelsPage } from "./pages/Channels";
import { DashboardPage } from "./pages/Dashboard";
import { PlannedPage } from "./pages/Planned";
import { ProjectEditorPage } from "./pages/ProjectEditor";
import { ProjectsPage } from "./pages/Projects";
import { SettingsPage } from "./pages/Settings";
import { BrandPage } from "./pages/studio/BrandPage";
import { CharactersPage } from "./pages/studio/CharactersPage";
import { ChannelDashboard } from "./pages/studio/ChannelDashboard";
import { EpisodeDetailPage } from "./pages/studio/EpisodeDetailPage";
import { EpisodesPage } from "./pages/studio/EpisodesPage";
import { LocationsPage } from "./pages/studio/LocationsPage";
import { SeriesPage } from "./pages/studio/SeriesPage";
import { StudioHome } from "./pages/studio/StudioHome";
import { StudioShell } from "./pages/studio/StudioShell";
import { TaskDetailPage, TasksPage } from "./pages/Tasks";

export function AppRoutes() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<DashboardPage />} />
        <Route path="channels" element={<ChannelsPage />} />
        <Route path="projects" element={<ProjectsPage />} />
        <Route path="projects/:projectId" element={<ProjectEditorPage />} />
        <Route path="studio" element={<StudioHome />} />
        <Route path="studio/:channelId" element={<StudioShell />}>
          <Route index element={<ChannelDashboard />} />
          <Route path="brand" element={<BrandPage />} />
          <Route path="series" element={<SeriesPage />} />
          <Route path="characters" element={<CharactersPage />} />
          <Route path="world" element={<LocationsPage />} />
          <Route path="episodes" element={<EpisodesPage />} />
          <Route path="episodes/:episodeId" element={<EpisodeDetailPage />} />
        </Route>
        <Route path="tasks" element={<TasksPage />} />
        <Route path="tasks/:taskId" element={<TaskDetailPage />} />
        <Route path="settings" element={<SettingsPage />} />
        <Route path="planned/:module" element={<PlannedPage />} />
        <Route path="*" element={<PlannedPage />} />
      </Route>
    </Routes>
  );
}
