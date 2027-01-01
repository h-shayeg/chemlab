import { createBrowserRouter, type RouteObject } from "react-router";
import { RouteError } from "./components/RouteError";
import { ScreenSkeleton } from "./components/ScreenSkeleton";
import { NotFoundPage } from "./features/not-found/NotFoundPage";
import { ProjectsPage } from "./features/projects/ProjectsPage";
import { openStartParam } from "./features/qr/startParam";

export function createRoutes(): RouteObject[] {
  return [
    {
      HydrateFallback: ScreenSkeleton,
      ErrorBoundary: RouteError,
      children: [
        { path: "/", element: <ProjectsPage /> },
        {
          path: "/new/project",
          lazy: {
            Component: async () =>
              (await import("./features/projects/ProjectFormPage")).ProjectFormPage,
          },
        },
        {
          path: "/p/:projectId",
          lazy: {
            Component: async () => (await import("./features/projects/ProjectPage")).ProjectPage,
          },
        },
        {
          path: "/p/:projectId/edit",
          lazy: {
            Component: async () =>
              (await import("./features/projects/ProjectFormPage")).ProjectFormPage,
          },
        },
        {
          path: "/p/:projectId/new-sample",
          lazy: {
            Component: async () =>
              (await import("./features/samples/SampleFormPage")).SampleFormPage,
          },
        },
        {
          path: "/s/:sampleId",
          lazy: {
            Component: async () => (await import("./features/samples/SamplePage")).SamplePage,
          },
        },
        {
          path: "/s/:sampleId/edit",
          lazy: {
            Component: async () =>
              (await import("./features/samples/SampleFormPage")).SampleFormPage,
          },
        },
        {
          path: "/s/:sampleId/repeat",
          lazy: {
            Component: async () =>
              (await import("./features/samples/SampleRepeatPage")).SampleRepeatPage,
          },
        },
        {
          path: "/r/:runId",
          lazy: {
            Component: async () => (await import("./features/runs/RunPage")).RunPage,
          },
        },
        {
          path: "/r/:runId/edit",
          lazy: {
            Component: async () => (await import("./features/runs/RunEditPage")).RunEditPage,
          },
        },
        {
          path: "/r/:runId/repeat",
          lazy: {
            Component: async () => (await import("./features/runs/RunRepeatPage")).RunRepeatPage,
          },
        },
        {
          path: "/s/:sampleId/new-run",
          lazy: {
            Component: async () => (await import("./features/runs/RunFormPage")).RunFormPage,
          },
        },
        {
          path: "/report/:scope/:scopeId",
          lazy: {
            Component: async () => (await import("./features/reports/ReportPage")).ReportPage,
          },
        },
        {
          path: "/search",
          lazy: {
            Component: async () => (await import("./features/search/SearchPage")).SearchPage,
          },
        },
        {
          path: "/inbox",
          lazy: {
            Component: async () => (await import("./features/inbox/InboxPage")).InboxPage,
          },
        },
        {
          path: "/invite",
          lazy: {
            Component: async () => (await import("./features/invite/InvitePage")).InvitePage,
          },
        },
        {
          path: "/workspaces",
          lazy: {
            Component: async () => (await import("./features/team/WorkspacesPage")).WorkspacesPage,
          },
        },
        {
          path: "/workspaces/new",
          lazy: {
            Component: async () => (await import("./features/team/NewTeamPage")).NewTeamPage,
          },
        },
        {
          path: "/team",
          lazy: {
            Component: async () => (await import("./features/team/TeamPage")).TeamPage,
          },
        },
        {
          path: "/join/:token",
          lazy: {
            Component: async () => (await import("./features/team/JoinPage")).JoinPage,
          },
        },
        {
          path: "/admin",
          lazy: {
            Component: async () => (await import("./features/admin/AdminPage")).AdminPage,
          },
        },
        {
          path: "/admin/users/:userId",
          lazy: {
            Component: async () => (await import("./features/admin/AdminUserPage")).AdminUserPage,
          },
        },
        {
          path: "/admin/settings",
          lazy: {
            Component: async () =>
              (await import("./features/admin/AdminSettingsPage")).AdminSettingsPage,
          },
        },
        {
          path: "/qr/:token",
          lazy: {
            Component: async () => (await import("./features/qr/QrOpenPage")).QrOpenPage,
          },
        },
        { path: "*", element: <NotFoundPage /> },
      ],
    },
  ];
}

export const routes = createRoutes();

export const router = createBrowserRouter(routes);
openStartParam(router);
