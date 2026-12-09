// D228: "Enable 3D motion" chip (More sheet). Phones only (coarse pointer + DeviceOrientation); the tap is the iOS permission gesture.
import { useState } from "react";
import { disableGyro, enableGyro, gyroCapable, useGyroEnabled } from "./useGyro";
import { useFxTier } from "./useFx";

export default function GyroChip() {
  const on = useGyroEnabled();
  const tier = useFxTier();
  const [denied, setDenied] = useState(false);
  if (!gyroCapable() || tier === "static") return null;
  return (
    <button type="button" aria-pressed={on} data-testid="gyro-chip"
      onClick={async () => { if (on) disableGyro(); else setDenied(!(await enableGyro())); }}>
      {on ? "3D motion: on" : denied ? "3D motion: not allowed" : "Enable 3D motion"}
    </button>
  );
}
