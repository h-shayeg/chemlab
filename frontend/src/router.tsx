import { createBrowserRouter, type RouteObject } from "react-router";
import { NotFoundPage } from "./features/not-found/NotFoundPage";
import { ProjectFormPage } from "./features/projects/ProjectFormPage";
import { ProjectPage } from "./features/projects/ProjectPage";
import { ProjectsPage } from "./features/projects/ProjectsPage";

export const routes: RouteObject[] = [
  { path: "/", element: <ProjectsPage /> },
  { path: "/new/project", element: <ProjectFormPage /> },
  { path: "/p/:projectId", element: <ProjectPage /> },
  { path: "/p/:projectId/edit", element: <ProjectFormPage /> },
  { path: "*", element: <NotFoundPage /> },
];

export const router = createBrowserRouter(routes);
