// D228: the "P" brand mark as a small 3D gold coin that flips once per route change (keyed by path; static tier = no flip).
import { useLocation } from "react-router-dom";

export default function Brand3D() {
  const { pathname } = useLocation();
  return (
    <span aria-hidden className="hf-coin" key={pathname}>
      <span className="hf-coin-face">P</span>
      <span className="hf-coin-back">P</span>
    </span>
  );
}
