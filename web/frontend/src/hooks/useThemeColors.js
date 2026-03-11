/**
 * Theme-aware color constants for D3/Canvas components.
 * CSS variables handle most styling, but D3 .attr('fill', ...) needs JS values.
 */
import { useMemo } from 'react';
import useThemeStore from '../store/themeStore';

const LIGHT = {
  // Canvas backgrounds
  bg: '#ffffff',
  canvasBg: '#f8fafc',

  // Text
  text: '#1e293b',
  textSecondary: '#64748b',
  textMuted: '#94a3b8',

  // Grid & axes
  grid: '#e2e8f0',
  gridLight: '#f1f5f9',
  axisLine: '#cbd5e1',

  // Track (LS)
  trackFree: '#cbd5e1',
  station: '#1e293b',
  stationLine: '#94a3b8',
  stationZone: 'rgba(100, 116, 139, 0.06)',
  stationZoneBorder: 'rgba(100, 116, 139, 0.15)',

  // Surfaces
  border: '#e2e8f0',
  surface: '#ffffff',
  surfaceAlt: '#f8fafc',
  surfaceElevated: '#ffffff',

  // Overlays & tooltips (always dark for readability)
  tooltipBg: 'rgba(15, 23, 42, 0.95)',
  tooltipText: '#f1f5f9',
  tooltipBorder: '#334155',
  overlayBg: 'rgba(255, 255, 255, 0.95)',

  // Schedule overlay
  scheduleLine: '#16a34a',

  // Shadows
  shadow: 'rgba(0, 0, 0, 0.1)',
  shadowStrong: 'rgba(0, 0, 0, 0.15)',
};

const DARK = {
  bg: '#0f172a',
  canvasBg: '#0f172a',

  text: '#e2e8f0',
  textSecondary: '#94a3b8',
  textMuted: '#64748b',

  grid: '#1e293b',
  gridLight: '#162033',
  axisLine: '#334155',

  trackFree: '#334155',
  station: '#f8fafc',
  stationLine: '#475569',
  stationZone: 'rgba(100, 116, 139, 0.08)',
  stationZoneBorder: 'rgba(100, 116, 139, 0.2)',

  border: '#334155',
  surface: '#1e293b',
  surfaceAlt: '#162033',
  surfaceElevated: '#1e293b',

  tooltipBg: 'rgba(15, 23, 42, 0.95)',
  tooltipText: '#f1f5f9',
  tooltipBorder: '#334155',
  overlayBg: 'rgba(15, 23, 42, 0.95)',

  scheduleLine: '#4ade80',

  shadow: 'rgba(0, 0, 0, 0.3)',
  shadowStrong: 'rgba(0, 0, 0, 0.5)',
};

export default function useThemeColors() {
  const theme = useThemeStore((s) => s.theme);
  return useMemo(() => (theme === 'dark' ? DARK : LIGHT), [theme]);
}

export { LIGHT, DARK };
