import { createBrowserRouter, type RouteObject } from "react-router";
import { NotFoundPage } from "./features/not-found/NotFoundPage";
import { ProjectFormPage } from "./features/projects/ProjectFormPage";
import { ProjectPage } from "./features/projects/ProjectPage";
import { ProjectsPage } from "./features/projects/ProjectsPage";
import { SampleFormPage } from "./features/samples/SampleFormPage";
import { SamplePage } from "./features/samples/SamplePage";

export const routes: RouteObject[] = [
  { path: "/", element: <ProjectsPage /> },
  { path: "/new/project", element: <ProjectFormPage /> },
  { path: "/p/:projectId", element: <ProjectPage /> },
  { path: "/p/:projectId/edit", element: <ProjectFormPage /> },
  { path: "/p/:projectId/new-sample", element: <SampleFormPage /> },
  { path: "/s/:sampleId", element: <SamplePage /> },
  { path: "/s/:sampleId/edit", element: <SampleFormPage /> },
  { path: "*", element: <NotFoundPage /> },
];

export const router = createBrowserRouter(routes);
