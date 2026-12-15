import { useEffect } from "react";
import { useNavigate } from "react-router";
import { WebApp } from "./sdk";

export function useBackButton(): void {
  const navigate = useNavigate();

  useEffect(() => {
    const handleClick = () => {
      void navigate(-1);
    };
    const button = WebApp.BackButton;
    button.onClick(handleClick);
    button.show();

    return () => {
      button.offClick(handleClick);
      button.hide();
    };
  }, [navigate]);
}
