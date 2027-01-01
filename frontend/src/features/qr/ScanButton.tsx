import { useState } from "react";
import { useNavigate } from "react-router";
import { fa } from "../../i18n/fa";
import { haptic } from "../../telegram/haptics";
import { canScanQr, scanQr } from "../../telegram/scan";
import { tokenFromQrText } from "./parse";

export function ScanButton() {
  const navigate = useNavigate();
  const [unknown, setUnknown] = useState(false);

  if (!canScanQr()) {
    return null;
  }

  function handleClick() {
    haptic.tap();
    setUnknown(false);
    scanQr(fa.qr.scanHint, (value) => {
      const token = tokenFromQrText(value);
      if (token) {
        haptic.success();
        void navigate(`/qr/${token}`);
      } else {
        haptic.error();
        setUnknown(true);
      }
    });
  }

  return (
    <div className="space-y-1.5">
      <button
        type="button"
        onClick={handleClick}
        className="w-full rounded-xl bg-section-bg py-2.5 text-sm font-medium text-accent active:opacity-70"
      >
        {fa.qr.scan}
      </button>
      {unknown ? (
        <p role="alert" className="text-center text-sm text-destructive">
          {fa.qr.unknownCode}
        </p>
      ) : null}
    </div>
  );
}
