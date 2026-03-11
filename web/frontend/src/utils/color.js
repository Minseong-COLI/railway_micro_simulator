/**
 * Train color palette for TG visualization.
 * Distinct colors for up to ~20 trains, then cycles.
 */
const PALETTE = [
  '#3b82f6', // blue
  '#ef4444', // red
  '#22c55e', // green
  '#f59e0b', // amber
  '#8b5cf6', // violet
  '#ec4899', // pink
  '#06b6d4', // cyan
  '#f97316', // orange
  '#14b8a6', // teal
  '#a855f7', // purple
  '#64748b', // slate
  '#84cc16', // lime
  '#e11d48', // rose
  '#0ea5e9', // sky
  '#d946ef', // fuchsia
  '#eab308', // yellow
  '#6366f1', // indigo
  '#10b981', // emerald
  '#78716c', // stone
  '#fb923c', // orange-light
];

const DOWN_COLOR = '#3b82f6'; // blue
const UP_COLOR = '#ef4444';   // red

/**
 * Get color for a train by index
 */
export function getTrainColor(index) {
  return PALETTE[index % PALETTE.length];
}

/**
 * Get color by direction
 */
export function getDirectionColor(direction) {
  return direction === 'UP' ? UP_COLOR : DOWN_COLOR;
}

/**
 * Incident type colors
 */
export const INCIDENT_COLORS = {
  EMERGENCY_STOP: '#ef4444',  // red
  TC_FAULT: '#eab308',        // yellow
  SPEED_RESTRICT: '#f97316',  // orange
};
