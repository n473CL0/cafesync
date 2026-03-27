// ── Cafe Sync — app.js ────────────────────────────────────────────────────
// Task 11: auth check, SDK init, device registration
// Tasks 12-15: listening, track polling, playback controls, sync adjustment

'use strict';

// ── DOM refs ──────────────────────────────────────────────────────────────
const loginBtn        = document.getElementById('login-btn');
const spotifyStatus   = document.getElementById('spotify-status');
const statusSection   = document.getElementById('status-section');
const listenSection   = document.getElementById('listen-section');
const trackSection    = document.getElementById('track-section');
const playbackSection = document.getElementById('playback-section');
const syncSection     = document.getElementById('sync-section');
const appStatusEl     = document.getElementById('app-status');
const statusText      = document.getElementById('status-text');
const errorMessage    = document.getElementById('error-message');
const debugLog        = document.getElementById('debug-log');
const toastEl         = document.getElementById('toast');
const toastMessage    = document.getElementById('toast-message');
const toastDismiss    = document.getElementById('toast-dismiss');

// ── State ─────────────────────────────────────────────────────────────────
let spotifyPlayer          = null;
let deviceId               = null;
let lastLogTs              = null;
let trackPollTimer         = null;
let currentTrack           = null;
let currentPositionEstimate = null;

// ── Helpers ───────────────────────────────────────────────────────────────
function debugAppend(line) {
  debugLog.textContent += line + '\n';
  debugLog.scrollTop = debugLog.scrollHeight;
}

function showError(msg) {
  errorMessage.textContent = msg;
  errorMessage.classList.remove('hidden');
}

function clearError() {
  errorMessage.textContent = '';
  errorMessage.classList.add('hidden');
}

function setAppStatus(status) {
  const prev = appStatusEl.className.replace('app-status', '').trim();
  appStatusEl.classList.remove(prev);
  appStatusEl.classList.add(status);
  statusText.textContent = status.replace(/_/g, ' ');
}

// ── Show/hide sections based on auth state ────────────────────────────────
function showDisconnected() {
  loginBtn.classList.remove('hidden');
  spotifyStatus.className = 'status-badge disconnected';
  spotifyStatus.textContent = 'Spotify: disconnected';

  statusSection.classList.add('hidden');
  listenSection.classList.add('hidden');
  trackSection.classList.add('hidden');
  playbackSection.classList.add('hidden');
  syncSection.classList.add('hidden');
}

function showConnected() {
  loginBtn.classList.add('hidden');
  spotifyStatus.className = 'status-badge connected';
  spotifyStatus.textContent = 'Spotify: connected';

  statusSection.classList.remove('hidden');
  listenSection.classList.remove('hidden');
  clearError();
}

// ── Spotify Web Playback SDK ──────────────────────────────────────────────
function loadSpotifySDK() {
  return new Promise((resolve) => {
    window.onSpotifyWebPlaybackSDKReady = resolve;
    const script = document.createElement('script');
    script.src = 'https://sdk.scdn.co/spotify-player.js';
    document.head.appendChild(script);
  });
}

async function initSDK(accessToken) {
  await loadSpotifySDK();

  spotifyPlayer = new Spotify.Player({
    name: 'Cafe Sync',
    getOAuthToken: (cb) => cb(accessToken),
    volume: 1.0,
  });

  spotifyPlayer.addListener('ready', async ({ device_id }) => {
    deviceId = device_id;
    debugAppend(`[SDK] Ready — device_id: ${device_id}`);
    try {
      await fetch('/playback/device', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ device_id }),
      });
      debugAppend('[SDK] Device registered with backend');
    } catch (err) {
      debugAppend(`[SDK] Failed to register device: ${err.message}`);
    }
  });

  spotifyPlayer.addListener('not_ready', ({ device_id }) => {
    debugAppend(`[SDK] Not ready — device_id: ${device_id}`);
    showError('Spotify SDK not ready. Check your Spotify Premium account and try refreshing.');
  });

  spotifyPlayer.addListener('initialization_error', ({ message }) => {
    debugAppend(`[SDK] Initialization error: ${message}`);
    showError(`SDK initialization error: ${message}`);
  });

  spotifyPlayer.addListener('authentication_error', ({ message }) => {
    debugAppend(`[SDK] Authentication error: ${message}`);
    showError('Spotify authentication error — please reconnect.');
    showDisconnected();
  });

  spotifyPlayer.addListener('account_error', ({ message }) => {
    debugAppend(`[SDK] Account error: ${message}`);
    showError('Spotify Premium is required for playback control.');
  });

  await spotifyPlayer.connect();
  debugAppend('[SDK] Connecting…');
}

// ── Initialization ────────────────────────────────────────────────────────
async function init() {
  debugAppend('[app] Checking Spotify auth status…');
  try {
    const res  = await fetch('/auth/status');
    const data = await res.json();

    if (!data.connected) {
      showDisconnected();
      debugAppend('[app] Not connected — showing login button');
      return;
    }

    showConnected();
    debugAppend('[app] Connected — initializing Spotify SDK…');

    const tokenRes  = await fetch('/auth/token');
    if (!tokenRes.ok) {
      showDisconnected();
      debugAppend('[app] Failed to retrieve access token — please reconnect');
      return;
    }
    const tokenData = await tokenRes.json();
    await initSDK(tokenData.access_token);

    // Start polling logs
    startLogPolling();

  } catch (err) {
    debugAppend(`[app] Init error: ${err.message}`);
    showError('Failed to connect to backend. Is the server running?');
  }
}

// ── Log polling (Task 15 stub) ────────────────────────────────────────────
function startLogPolling() {
  setInterval(async () => {
    try {
      const url = lastLogTs ? `/logs?since=${encodeURIComponent(lastLogTs)}` : '/logs';
      const res  = await fetch(url);
      const data = await res.json();
      if (data.logs && data.logs.length > 0) {
        data.logs.forEach((entry) => {
          debugAppend(`[${entry.timestamp}] ${entry.severity}: ${entry.message}`);
          lastLogTs = entry.timestamp;
        });
      }
    } catch (_) { /* silent */ }
  }, 2000);
}

// ── Track polling ─────────────────────────────────────────────────────────
const ACTIVE_STATES = new Set(['listening', 'identifying', 'matched', 'playback_started', 'sync_adjustment_active']);

function startTrackPolling() {
  if (trackPollTimer) return;
  trackPollTimer = setInterval(pollTrack, 1000);
}

function stopTrackPolling() {
  if (trackPollTimer) {
    clearInterval(trackPollTimer);
    trackPollTimer = null;
  }
}

async function pollTrack() {
  try {
    const res  = await fetch('/track');
    const data = await res.json();
    const { status, track, position_estimate } = data;

    setAppStatus(status);

    if (!ACTIVE_STATES.has(status)) {
      stopTrackPolling();
    }

    if (status === 'matched' || status === 'playback_started' || status === 'sync_adjustment_active') {
      if (track) {
        currentTrack = track;
        showTrackCard(track, position_estimate);
      }
      if (position_estimate) {
        currentPositionEstimate = position_estimate;
        updatePositionEstimate(position_estimate);
      }
      playbackSection.classList.remove('hidden');

      // Auto-play as soon as we have a match and a registered device
      if (status === 'matched' && track && track.uri && deviceId) {
        autoPlay(track.uri, position_estimate ? (position_estimate.ms ?? 0) : 0);
      }
    }

    if (status === 'error') {
      stopTrackPolling();
      resetListenButtons();
    }
  } catch (err) {
    debugAppend(`[poll] Error: ${err.message}`);
  }
}

function showTrackCard(track, position_estimate) {
  trackSection.classList.remove('hidden');

  document.getElementById('track-title').textContent  = track.title  || '—';
  document.getElementById('track-artist').textContent = track.artist || '—';

  const albumArt = document.getElementById('album-art');
  if (track.album_art_url) {
    albumArt.src = track.album_art_url;
    albumArt.classList.remove('hidden');
  } else {
    albumArt.classList.add('hidden');
  }

  const confidenceEl = document.getElementById('track-confidence');
  if (track.confidence != null && position_estimate) {
    const mode = position_estimate.automatic ? 'automatic' : 'fallback';
    confidenceEl.textContent =
      `Confidence: ${track.confidence} | Position: ${position_estimate.ms}ms (${position_estimate.confidence}, ${mode})`;
  } else if (track.confidence != null) {
    confidenceEl.textContent = `Confidence: ${track.confidence}`;
  } else {
    confidenceEl.textContent = '';
  }
}

function updatePositionEstimate(position_estimate) {
  const estimateMs  = document.getElementById('estimate-ms');
  const estimateConf = document.getElementById('estimate-confidence');
  if (estimateMs)   estimateMs.textContent  = position_estimate.ms ?? '—';
  if (estimateConf) {
    const mode = position_estimate.automatic ? 'automatic' : 'fallback';
    estimateConf.textContent = `${position_estimate.confidence}, ${mode}`;
  }
}

function resetListenButtons() {
  const startBtn = document.getElementById('start-btn');
  const stopBtn  = document.getElementById('stop-btn');
  startBtn.disabled = false;
  stopBtn.disabled  = true;
  startBtn.classList.remove('listening-active');
}

// ── Listening controls (Task 12) ──────────────────────────────────────────
document.getElementById('start-btn').addEventListener('click', async () => {
  const startBtn = document.getElementById('start-btn');
  const stopBtn  = document.getElementById('stop-btn');

  startBtn.disabled = true;
  stopBtn.disabled  = false;
  startBtn.classList.add('listening-active');
  clearError();
  setAppStatus('listening');
  _autoPlayFired = false;
  startTrackPolling();

  try {
    const res  = await fetch('/listen/start', { method: 'POST' });
    const data = await res.json();

    if (!res.ok) {
      const detail = data.detail || data.error || 'Unknown error';
      if (res.status === 503) {
        showError('Microphone unavailable. Check that your microphone is connected and not in use by another app.');
      } else if (res.status === 401) {
        showError('Spotify session expired. Please reconnect your Spotify account.');
        showDisconnected();
      } else if (res.status === 404 && data.error === 'track_not_found') {
        showError('Song recognized but not found on Spotify. It may not be available in your region.');
      } else if (res.status === 404) {
        showError('No song recognized. Try again in a quieter spot or move closer to the speaker.');
      } else {
        showError(`Error: ${detail}`);
      }
      setAppStatus('error');
      stopTrackPolling();
      resetListenButtons();
    }
    // On success, polling will pick up the matched status automatically
  } catch (err) {
    showError(`Request failed: ${err.message}`);
    setAppStatus('error');
    stopTrackPolling();
    resetListenButtons();
  }
});

document.getElementById('stop-btn').addEventListener('click', async () => {
  try {
    await fetch('/listen/stop', { method: 'POST' });
  } catch (_) { /* best-effort */ }
  stopTrackPolling();
  setAppStatus('idle');
  resetListenButtons();
  clearError();
});

// ── Auto-play after recognition ───────────────────────────────────────────
let _autoPlayFired = false;

async function autoPlay(uri, positionMs) {
  if (_autoPlayFired) return;
  _autoPlayFired = true;

  debugAppend(`[auto-play] Loading track uri=${uri} at ${positionMs}ms`);
  try {
    const res = await fetch('/playback/play', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ uri, position_ms: positionMs }),
    });
    if (!res.ok) {
      const data = await res.json();
      if (res.status === 401) {
        showError('Spotify session expired. Please reconnect your Spotify account.');
        showDisconnected();
      } else {
        showError(`Auto-play failed: ${data.detail || data.error || res.status}`);
      }
      _autoPlayFired = false;
      return;
    }
  } catch (err) {
    showError(`Auto-play failed: ${err.message}`);
    _autoPlayFired = false;
    return;
  }

  document.getElementById('position-ms').textContent = positionMs;
  setAppStatus('playback_started');
  syncSection.classList.remove('hidden');
  document.getElementById('redetect-btn').classList.remove('hidden');
  clearError();
  debugAppend(`[auto-play] Started at ${positionMs}ms`);
  stopTrackPolling();
  resetListenButtons();
}

// ── Playback controls (Task 13) ───────────────────────────────────────────
document.getElementById('play-btn').addEventListener('click', async () => {
  if (!deviceId) {
    showError('Spotify SDK not ready. Make sure you have Spotify Premium and try refreshing the page.');
    return;
  }

  const positionMs = currentPositionEstimate ? (currentPositionEstimate.ms ?? 0) : 0;

  try {
    const res = await fetch('/playback/seek', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ position_ms: positionMs }),
    });
    if (!res.ok) {
      const data = await res.json();
      if (res.status === 401) {
        showError('Spotify session expired. Please reconnect your Spotify account.');
        loginBtn.classList.remove('hidden');
      } else {
        showError(`Seek failed: ${data.detail || data.error || res.status}`);
      }
      return;
    }
  } catch (err) {
    showError(`Play failed: ${err.message}`);
    return;
  }

  try {
    await spotifyPlayer.resume();
  } catch (err) {
    debugAppend(`[SDK] resume error: ${err.message}`);
  }

  document.getElementById('position-ms').textContent = positionMs;
  setAppStatus('playback_started');
  syncSection.classList.remove('hidden');
  document.getElementById('redetect-btn').classList.remove('hidden');
  clearError();
  debugAppend(`[play] Seeked to ${positionMs}ms and resumed`);
});

document.getElementById('pause-btn').addEventListener('click', async () => {
  try {
    const res = await fetch('/playback/pause', { method: 'POST' });
    if (!res.ok) {
      const data = await res.json();
      showError(`Pause failed: ${data.detail || data.error || res.status}`);
      return;
    }
  } catch (err) {
    showError(`Pause failed: ${err.message}`);
    return;
  }

  try {
    await spotifyPlayer.pause();
  } catch (err) {
    debugAppend(`[SDK] pause error: ${err.message}`);
  }

  debugAppend('[play] Paused');
});

document.getElementById('resume-btn').addEventListener('click', async () => {
  try {
    const res = await fetch('/playback/resume', { method: 'POST' });
    if (!res.ok) {
      const data = await res.json();
      showError(`Resume failed: ${data.detail || data.error || res.status}`);
      return;
    }
  } catch (err) {
    showError(`Resume failed: ${err.message}`);
    return;
  }

  try {
    await spotifyPlayer.resume();
  } catch (err) {
    debugAppend(`[SDK] resume error: ${err.message}`);
  }

  debugAppend('[play] Resumed');
});

// ── Sync adjustment (Task 13) ─────────────────────────────────────────────
document.querySelectorAll('.btn-sync').forEach((btn) => {
  btn.addEventListener('click', async () => {
    const offset = parseInt(btn.dataset.offset, 10);

    let data;
    try {
      const res = await fetch('/playback/adjust', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ offset_ms: offset }),
      });
      data = await res.json();
      if (!res.ok) {
        showError(`Adjust failed: ${data.detail || data.error || res.status}`);
        return;
      }
    } catch (err) {
      showError(`Adjust failed: ${err.message}`);
      return;
    }

    const { playback_position_ms, sync_offset_ms } = data;

    try {
      await spotifyPlayer.seek(playback_position_ms);
    } catch (err) {
      debugAppend(`[SDK] seek error: ${err.message}`);
    }

    document.getElementById('position-ms').textContent   = playback_position_ms;
    document.getElementById('sync-offset-ms').textContent = sync_offset_ms;
    setAppStatus('sync_adjustment_active');
    debugAppend(`[sync] offset=${offset}ms → position=${playback_position_ms}ms, total_offset=${sync_offset_ms}ms`);
  });
});

// ── Toast ─────────────────────────────────────────────────────────────────
let _toastTimer    = null;   // countdown before seek
let _pendingSeek   = null;   // { position_ms } to apply after delay

function showToast(msg, onExpire) {
  clearToast();
  toastMessage.textContent = msg;
  toastEl.classList.remove('hidden');
  _pendingSeek = onExpire;
  _toastTimer  = setTimeout(() => {
    hideToast();
    if (_pendingSeek) { _pendingSeek(); _pendingSeek = null; }
  }, 3000);
}

function hideToast() {
  toastEl.classList.add('hidden');
  toastMessage.textContent = '';
}

function clearToast() {
  if (_toastTimer) { clearTimeout(_toastTimer); _toastTimer = null; }
  _pendingSeek = null;
  hideToast();
}

toastDismiss.addEventListener('click', () => {
  clearToast();   // cancels pending seek
  debugAppend('[redetect] Toast dismissed — seek cancelled');
});

// ── Re-detect (Task 14) ───────────────────────────────────────────────────
document.getElementById('redetect-btn').addEventListener('click', async () => {
  const btn = document.getElementById('redetect-btn');
  btn.disabled = true;
  clearError();
  debugAppend('[redetect] Starting re-detection…');

  let data;
  try {
    const res = await fetch('/listen/redetect', { method: 'POST' });
    data = await res.json();

    if (!res.ok) {
      const detail = data.detail || data.error || res.status;
      if (res.status === 401) {
        showError('Spotify session expired. Please reconnect your Spotify account.');
        loginBtn.classList.remove('hidden');
      } else if (res.status === 503) {
        showError('Microphone unavailable. Check that your microphone is connected and not in use by another app.');
      } else {
        showError('Re-detection failed. Current playback position unchanged.');
      }
      debugAppend(`[redetect] Error ${res.status}: ${detail}`);
      btn.disabled = false;
      return;
    }
  } catch (err) {
    showError('Re-detection failed. Current playback position unchanged.');
    debugAppend(`[redetect] Request failed: ${err.message}`);
    btn.disabled = false;
    return;
  }

  const { position_estimate, diff_ms } = data;

  // Update displayed estimate
  if (position_estimate) {
    currentPositionEstimate = position_estimate;
    updatePositionEstimate(position_estimate);
  }

  const applySeek = async () => {
    const posMs = position_estimate.ms;
    try {
      const res = await fetch('/playback/seek', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ position_ms: posMs }),
      });
      if (!res.ok) {
        const d = await res.json();
        showError(`Seek failed: ${d.detail || d.error || res.status}`);
        return;
      }
    } catch (err) {
      showError(`Seek failed: ${err.message}`);
      return;
    }
    try {
      await spotifyPlayer.seek(posMs);
    } catch (err) {
      debugAppend(`[SDK] seek error: ${err.message}`);
    }
    document.getElementById('position-ms').textContent = posMs;
    debugAppend(`[redetect] Seeked to ${posMs}ms (diff was ${diff_ms}ms)`);
  };

  if (diff_ms === 0) {
    // No difference — apply immediately, no toast
    await applySeek();
  } else {
    const absDiff = Math.abs(diff_ms);
    const dir     = diff_ms > 0 ? 'ahead' : 'behind';
    showToast(`audio appears ${dir} by ~${absDiff} ms, applying in 3s`, applySeek);
    debugAppend(`[redetect] diff=${diff_ms}ms — showing toast`);
  }

  btn.disabled = false;
});

// ── Boot ──────────────────────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', init);
