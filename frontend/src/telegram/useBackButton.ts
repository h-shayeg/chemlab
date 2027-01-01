import { useEffect } from "react";
import { useLocation, useNavigate } from "react-router";
import { goBackOr } from "../lib/nav";
import { WebApp } from "./sdk";

export function useBackButton(): void {
  const navigate = useNavigate();
  const location = useLocation();

  useEffect(() => {
    const handleClick = () => {
      // A page opened straight from a bot button has nothing to go back to.
      goBackOr(navigate, location, "/");
    };
    const button = WebApp.BackButton;
    button.onClick(handleClick);
    button.show();

    return () => {
      button.offClick(handleClick);
      button.hide();
    };
  }, [navigate, location]);
}
