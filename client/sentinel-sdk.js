/**
 * SentinelShield AI Client Telemetry SDK
 * Captures micro-behavioral biometrics (keystrokes, pointers, motion)
 */
class SentinelShield {
  constructor(config = {}) {
    this.endpoint = config.endpoint || '/api/v1/telemetry/evaluate';
    this.streamEndpoint = config.streamEndpoint || null;
    this.apiKey = config.apiKey || null;
    this.userId = config.userId || null;
    this.clientAppId = config.clientAppId || 'sentinel_sdk_demo';
    this.deviceFingerprint = config.deviceFingerprint || 'browser_demo';
    this.sessionId = config.sessionId || this._generateUUID();
    this.flushIntervalMs = config.flushIntervalMs || 2000; // Auto-flush every 2 seconds
    this.maxBufferSize = config.maxBufferSize || 150;

    // Internal State Buffers
    this.keystrokeBuffer = [];
    this.pointerBuffer = [];
    this.motionBuffer = [];
    
    // Keystroke state tracker: maps key -> timestamp down
    this.activeKeyDowns = new Map();
    this.lastKeyUpTime = null;

    // SDK State
    this.isTracking = false;
    this.flushTimer = null;

    // Bind event handlers to maintain correct 'this' context
    this._handleKeyDown = this._handleKeyDown.bind(this);
    this._handleKeyUp = this._handleKeyUp.bind(this);
    this._handlePointerMove = this._handlePointerMove.bind(this);
    this._handleDeviceMotion = this._handleDeviceMotion.bind(this);
  }

  /**
   * Initialize and start listeners
   */
  start() {
    if (this.isTracking) return;
    this.isTracking = true;

    // 1. Keystroke listeners (passive: true guarantees thread non-blocking)
    window.addEventListener('keydown', this._handleKeyDown, { passive: true, capture: true });
    window.addEventListener('keyup', this._handleKeyUp, { passive: true, capture: true });

    // 2. Pointer/Touch dynamics
    window.addEventListener('pointermove', this._handlePointerMove, { passive: true });

    // 3. Sensor Fusion (Orientation / Gyro)
    if (window.DeviceMotionEvent) {
      window.addEventListener('devicemotion', this._handleDeviceMotion, { passive: true });
    }

    // Start automated batching pipeline
    this.flushTimer = setInterval(() => this.flush(), this.flushIntervalMs);
    console.log(`[SentinelShield] Engine initialized. Session: ${this.sessionId}`);
  }

  /**
   * Stop tracking and remove listeners
   */
  stop() {
    if (!this.isTracking) return;
    this.isTracking = false;

    window.removeEventListener('keydown', this._handleKeyDown, { capture: true });
    window.removeEventListener('keyup', this._handleKeyUp, { capture: true });
    window.removeEventListener('pointermove', this._handlePointerMove);
    if (window.DeviceMotionEvent) {
      window.removeEventListener('devicemotion', this._handleDeviceMotion);
    }

    if (this.flushTimer) clearInterval(this.flushTimer);
    console.log('[SentinelShield] Engine stopped.');
  }

  // =========================================================================
  // KEYSTROKE DYNAMICS
  // =========================================================================

  _handleKeyDown(event) {
    const now = performance.now();
    const keyId = event.code || 'Unknown';

    // Prevent key-repeat events (holding down a key) from warping metrics
    if (event.repeat) return;

    if (!this.activeKeyDowns.has(keyId)) {
      this.activeKeyDowns.set(keyId, {
        timeDown: now,
        isSensitiveField: this._isSensitiveElement(event.target)
      });
    }
  }

  _handleKeyUp(event) {
    const now = performance.now();
    const keyId = event.code || 'Unknown';

    if (!this.activeKeyDowns.has(keyId)) return;

    const keyDownData = this.activeKeyDowns.get(keyId);
    this.activeKeyDowns.delete(keyId);

    // Calculate Dwell Time (Key Hold Duration)
    const dwellTime = now - keyDownData.timeDown;

    // Calculate Flight Time (Time between previous key release and this key press)
    const flightTime = this.lastKeyUpTime ? keyDownData.timeDown - this.lastKeyUpTime : 0;
    this.lastKeyUpTime = now;

    // PRIVACY GUARD: Never log raw characters typed in password or card fields
    const safeKeyLabel = keyDownData.isSensitiveField ? '[MASKED]' : event.key;

    this.keystrokeBuffer.push({
      key: safeKeyLabel,
      dwellMs: Math.round(dwellTime * 100) / 100,
      flightMs: Math.round(flightTime * 100) / 100,
      timestamp: Math.round(now)
    });

    this._enforceBufferCap(this.keystrokeBuffer);
  }

  // =========================================================================
  // POINTER DYNAMICS
  // =========================================================================

  _handlePointerMove(event) {
    // Throttle high-frequency events (sample roughly every 30ms)
    const now = performance.now();
    const lastPoint = this.pointerBuffer[this.pointerBuffer.length - 1];

    if (lastPoint && (now - lastPoint.t < 30)) return;

    this.pointerBuffer.push({
      x: Math.round(event.clientX),
      y: Math.round(event.clientY),
      t: Math.round(now),
      p: event.pressure !== undefined ? Math.round(event.pressure * 100) / 100 : 0,
      type: event.pointerType // 'mouse', 'touch', or 'pen'
    });

    this._enforceBufferCap(this.pointerBuffer);
  }

  // =========================================================================
  // SENSOR FUSION (GYRO / ACCELEROMETER)
  // =========================================================================

  _handleDeviceMotion(event) {
    const now = performance.now();
    const lastMotion = this.motionBuffer[this.motionBuffer.length - 1];

    // Throttle motion capturing to every 50ms
    if (lastMotion && (now - lastMotion.t < 50)) return;

    const acc = event.accelerationIncludingGravity || { x: 0, y: 0, z: 0 };
    const rot = event.rotationRate || { alpha: 0, beta: 0, gamma: 0 };

    this.motionBuffer.push({
      ax: Math.round((acc.x || 0) * 100) / 100,
      ay: Math.round((acc.y || 0) * 100) / 100,
      az: Math.round((acc.z || 0) * 100) / 100,
      rx: Math.round((rot.alpha || 0) * 100) / 100,
      ry: Math.round((rot.beta || 0) * 100) / 100,
      rz: Math.round((rot.gamma || 0) * 100) / 100,
      t: Math.round(now)
    });

    this._enforceBufferCap(this.motionBuffer);
  }

  // =========================================================================
  // TELEMETRY PAYLOAD PACKAGING & FLUSHING
  // =========================================================================

  /**
   * Package raw telemetry into structured JSON payload
   */
  getTelemetryPayload() {
    return {
      session_id: this.sessionId,
      client_timestamp: Date.now(),
      viewport: {
        width: window.innerWidth,
        height: window.innerHeight,
        device_pixel_ratio: window.devicePixelRatio || 1
      },
      user_agent: navigator.userAgent,
      telemetry: {
        keystrokes: [...this.keystrokeBuffer],
        pointer_events: [...this.pointerBuffer],
        device_motion: [...this.motionBuffer]
      }
    };
  }

  /**
   * Send captured batch to FastAPI backend
   */
  async flush() {
    if (!this.streamEndpoint) return;
    if (
      this.keystrokeBuffer.length === 0 &&
      this.pointerBuffer.length === 0 &&
      this.motionBuffer.length === 0
    ) {
      return; // No activity to flush
    }

    const payload = this.getTelemetryPayload();

    // Drain buffers immediately to prevent duplicate sends during async call
    this.keystrokeBuffer = [];
    this.pointerBuffer = [];
    this.motionBuffer = [];

    try {
      if (navigator.sendBeacon) {
        // High-reliability non-blocking transmission (preferred for analytics/security)
        const blob = new Blob([JSON.stringify(payload)], { type: 'application/json' });
        navigator.sendBeacon(this.streamEndpoint, blob);
      } else {
        await fetch(this.streamEndpoint, {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'X-Sentinel-Key': this.apiKey || ''
          },
          body: JSON.stringify(payload),
          keepalive: true
        });
      }
    } catch (err) {
      console.warn('[SentinelShield] Flush failed:', err);
    }
  }

  async evaluateTransaction({ userId, recipientAccount, amount, currency = 'NGN' }) {
    const keystrokes = this.keystrokeBuffer;
    const average = (values, fallback) => values.length
      ? values.reduce((sum, value) => sum + value, 0) / values.length
      : fallback;
    const motion = this.motionBuffer[this.motionBuffer.length - 1];
    const payload = {
      client_app_id: this.clientAppId || 'sentinel_sdk_demo',
      device_fingerprint: this.deviceFingerprint || 'browser_demo',
      user_id: userId || this.userId,
      transaction_details: {
        recipient_account: recipientAccount,
        amount: Number(amount),
        currency
      },
      sdk_telemetry_vector: {
        tilt_pitch_deg: motion ? Math.max(-180, Math.min(180, motion.ry || 0)) : 33.0,
        roll_deg: motion ? Math.max(-180, Math.min(180, motion.rx || 0)) : -4.0,
        amount_flight_ms: average(keystrokes.map(event => event.flightMs), 190.0),
        amount_dwell_ms: average(keystrokes.map(event => event.dwellMs), 88.0),
        pin_flight_ms: average(keystrokes.map(event => event.flightMs), 175.0),
        pin_dwell_ms: average(keystrokes.map(event => event.dwellMs), 82.0)
      }
    };

    if (!payload.user_id) throw new Error('A userId is required for evaluation.');
    const response = await fetch(this.endpoint, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...(this.apiKey ? { 'X-Sentinel-API-Key': this.apiKey } : {})
      },
      body: JSON.stringify(payload)
    });
    if (!response.ok) throw new Error(`Evaluation failed (${response.status}).`);
    this.keystrokeBuffer = [];
    this.pointerBuffer = [];
    this.motionBuffer = [];
    return response.json();
  }

  // =========================================================================
  // HELPER UTILITIES
  // =========================================================================

  _isSensitiveElement(element) {
    if (!element) return false;
    const type = element.getAttribute('type') || '';
    const name = element.getAttribute('name') || '';
    const autocomplete = element.getAttribute('autocomplete') || '';

    return (
      type === 'password' ||
      type === 'number' ||
      name.includes('card') ||
      name.includes('cvv') ||
      name.includes('ssn') ||
      autocomplete.includes('cc-')
    );
  }

  _enforceBufferCap(buffer) {
    if (buffer.length > this.maxBufferSize) {
      buffer.shift(); // Drop oldest entry if client generates excessive events
    }
  }

  _generateUUID() {
    return 'sess_' + Math.random().toString(36).substring(2, 15) + Date.now().toString(36);
  }
}