import { RouterProvider } from "react-router/dom";
import { OutsideTelegram } from "./features/outside/OutsideTelegram";
import { router } from "./router";
import { isInsideTelegram } from "./telegram/sdk";

export function App() {
  if (!isInsideTelegram()) {
    return <OutsideTelegram />;
  }
  return <RouterProvider router={router} />;
}
