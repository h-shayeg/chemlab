import { useEffect, useRef } from "react";
import { WebApp } from "./sdk";

export interface MainButtonOptions {
  enabled?: boolean;
  loading?: boolean;
}

export function useMainButton(
  text: string,
  onClick: () => void,
  options: MainButtonOptions = {},
): void {
  const { enabled = true, loading = false } = options;
  const onClickRef = useRef(onClick);

  useEffect(() => {
    onClickRef.current = onClick;
  }, [onClick]);

  useEffect(() => {
    WebApp.MainButton.setText(text);
  }, [text]);

  useEffect(() => {
    const handler = () => {
      onClickRef.current();
    };
    const button = WebApp.MainButton;
    button.onClick(handler);
    button.show();

    return () => {
      button.offClick(handler);
      button.hide();
    };
  }, []);

  useEffect(() => {
    if (enabled) {
      WebApp.MainButton.enable();
    } else {
      WebApp.MainButton.disable();
    }
  }, [enabled]);

  useEffect(() => {
    if (loading) {
      WebApp.MainButton.showProgress(false);
    } else {
      WebApp.MainButton.hideProgress();
    }
  }, [loading]);
}
