import type { Location, NavigateFunction } from "react-router";

export function goBackOr(
  navigate: NavigateFunction,
  location: Pick<Location, "key">,
  fallback: string,
): void {
  if (location.key !== "default") {
    void navigate(-1);
  } else {
    void navigate(fallback, { replace: true });
  }
}
