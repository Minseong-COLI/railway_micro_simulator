/**
 * WebSocket client for real-time simulation streaming.
 *
 * Protocol:
 *   Client sends: { model, seed, date, max_events?, incidents? }
 *   Server sends: { type: "init", stations, train_dirs }
 *                  { type: "progress", processed, sim_time, tg_points }
 *                  { type: "completed", sim_id, summary }
 *                  { type: "error", message }
 */

export function connectSimulation(params, callbacks) {
  const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
  const wsUrl = `${protocol}//${window.location.host}/ws/simulate`;

  const ws = new WebSocket(wsUrl);
  let finished = false; // track if we received a terminal message

  ws.onopen = () => {
    ws.send(JSON.stringify(params));
  };

  ws.onmessage = (event) => {
    try {
      const msg = JSON.parse(event.data);
      switch (msg.type) {
        case 'init':
          callbacks.onInit?.(msg);
          break;
        case 'progress':
          callbacks.onProgress?.(msg);
          break;
        case 'completed':
          finished = true;
          callbacks.onCompleted?.(msg);
          break;
        case 'error':
          finished = true;
          callbacks.onError?.(msg.message);
          break;
        default:
          break;
      }
    } catch (e) {
      console.warn('[WS] Failed to parse message:', e);
    }
  };

  ws.onerror = () => {
    if (!finished) {
      callbacks.onError?.('WebSocket connection error');
    }
  };

  ws.onclose = (event) => {
    if (!finished && !event.wasClean && event.code !== 1000) {
      callbacks.onError?.(`WebSocket closed unexpectedly (code: ${event.code})`);
    }
  };

  return ws;
}
