// Adapted from HyperFrames (github.com/heygen-com/hyperframes), Apache-2.0
import { Children, cloneElement, isValidElement, type CSSProperties, type ReactElement, type ReactNode } from "react";

/**
 * grid-card-assemble: children fade in and slide 12 px into place, staggered (0.1 s gap, 0.65 s, power3.out, no overshoot).
 * Adds a class + a CSS variable to each child element (no wrapper, so grids keep working). The animation runs when a child
 * MOUNTS only: a data refetch re-renders existing children without replaying it. Reduced motion: no animation (CSS).
 */
export default function Assemble({ children, step = 100, max = 12 }: { children: ReactNode; step?: number; max?: number }) {
  let i = 0;
  return (
    <>
      {Children.map(children, (c) => {
        if (!isValidElement(c)) return c;
        const el = c as ReactElement<{ className?: string; style?: CSSProperties }>;
        const delay = Math.min(i++, max) * step;
        return cloneElement(el, {
          className: `${el.props.className ?? ""} hf-assemble`.trim(),
          style: { ...el.props.style, ["--hf-delay" as string]: `${delay}ms` } as CSSProperties,
        });
      })}
    </>
  );
}
