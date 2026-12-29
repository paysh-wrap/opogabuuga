// D228: shared, framework-free tilt input (gyro on phones, touch-drag on the hero) read by the WebGL camera each frame.
// x, y in -1..1. Written by useGyro / hero drag; never by a timer.
export const tiltInput = { x: 0, y: 0, active: false };
