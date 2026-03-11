/**
 * Format ISO datetime string to HH:MM:SS
 */
export function formatTime(isoStr) {
  if (!isoStr) return '';
  const d = new Date(isoStr);
  return d.toLocaleTimeString('ko-KR', { hour12: false });
}

/**
 * Format ISO datetime string to HH:MM
 */
export function formatTimeShort(isoStr) {
  if (!isoStr) return '';
  const d = new Date(isoStr);
  return d.toLocaleTimeString('ko-KR', { hour12: false, hour: '2-digit', minute: '2-digit' });
}

/**
 * Format seconds to human-readable duration (e.g., "5분 30초")
 */
export function formatDuration(seconds) {
  if (seconds == null) return '';
  const m = Math.floor(seconds / 60);
  const s = Math.round(seconds % 60);
  if (m === 0) return `${s}초`;
  if (s === 0) return `${m}분`;
  return `${m}분 ${s}초`;
}

/**
 * Format delay seconds with sign (e.g., "+30초", "-15초")
 */
export function formatDelay(seconds) {
  if (seconds == null || seconds === 0) return '정시';
  const sign = seconds > 0 ? '+' : '';
  return `${sign}${formatDuration(Math.abs(seconds))}`;
}
