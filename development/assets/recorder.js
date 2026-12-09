/* Microphone capture. Records PCM, converts to 16 kHz mono WAV, hands a data URL to Dash. */
(function () {
  let ctx = null, stream = null, processor = null, source = null;
  let chunks = [], recording = false, startedAt = 0, timer = null, sampleRate = 48000;

  function fmt(ms) {
    const s = Math.floor(ms / 1000);
    return String(Math.floor(s / 60)).padStart(2, "0") + ":" + String(s % 60).padStart(2, "0");
  }

  function setText(id, text, color) {
    const el = document.getElementById(id);
    if (!el) return;
    el.textContent = text;
    if (color) el.style.color = color;
  }

  function downsample(buffer, inRate, outRate) {
    if (inRate === outRate) return buffer;
    const ratio = inRate / outRate;
    const outLength = Math.round(buffer.length / ratio);
    const out = new Float32Array(outLength);
    for (let i = 0; i < outLength; i++) {
      const start = Math.floor(i * ratio);
      const end = Math.min(buffer.length, Math.floor((i + 1) * ratio));
      let sum = 0, n = 0;
      for (let j = start; j < end; j++) { sum += buffer[j]; n++; }
      out[i] = n ? sum / n : 0;
    }
    return out;
  }

  function encodeWav(samples, rate) {
    const buffer = new ArrayBuffer(44 + samples.length * 2);
    const view = new DataView(buffer);
    const writeStr = (off, s) => { for (let i = 0; i < s.length; i++) view.setUint8(off + i, s.charCodeAt(i)); };
    writeStr(0, "RIFF");
    view.setUint32(4, 36 + samples.length * 2, true);
    writeStr(8, "WAVE"); writeStr(12, "fmt ");
    view.setUint32(16, 16, true); view.setUint16(20, 1, true); view.setUint16(22, 1, true);
    view.setUint32(24, rate, true); view.setUint32(28, rate * 2, true);
    view.setUint16(32, 2, true); view.setUint16(34, 16, true);
    writeStr(36, "data"); view.setUint32(40, samples.length * 2, true);
    let off = 44;
    for (let i = 0; i < samples.length; i++, off += 2) {
      const s = Math.max(-1, Math.min(1, samples[i]));
      view.setInt16(off, s < 0 ? s * 0x8000 : s * 0x7FFF, true);
    }
    return new Blob([view], { type: "audio/wav" });
  }

  function toBase64(blob) {
    return new Promise((resolve) => {
      const reader = new FileReader();
      reader.onloadend = () => resolve(reader.result);
      reader.readAsDataURL(blob);
    });
  }

  function merge(parts) {
    let len = 0;
    parts.forEach((p) => (len += p.length));
    const merged = new Float32Array(len);
    let off = 0;
    parts.forEach((p) => { merged.set(p, off); off += p.length; });
    return merged;
  }

  async function start() {
    if (recording) return;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true } });
    } catch (err) {
      setText("rec-status", "Microphone blocked by the browser", "#ff8080");
      return;
    }
    ctx = new (window.AudioContext || window.webkitAudioContext)();
    sampleRate = ctx.sampleRate;
    source = ctx.createMediaStreamSource(stream);
    processor = ctx.createScriptProcessor(4096, 1, 1);
    chunks = [];
    processor.onaudioprocess = (e) => {
      if (recording) chunks.push(new Float32Array(e.inputBuffer.getChannelData(0)));
    };
    source.connect(processor);
    processor.connect(ctx.destination);
    recording = true;
    startedAt = Date.now();
    setText("rec-status", "Recording", "#ff8a8a");
    setText("mic-note", "Speak normally, 2 to 8 seconds.");
    const dot = document.getElementById("rec-dot");
    if (dot) dot.style.animation = "pulse 1s infinite";
    document.getElementById("rec-start")?.setAttribute("disabled", "disabled");
    document.getElementById("rec-stop")?.removeAttribute("disabled");
    timer = setInterval(() => setText("rec-timer", fmt(Date.now() - startedAt)), 200);
  }

  async function stop() {
    if (!recording) return;
    recording = false;
    clearInterval(timer);
    const captured = merge(chunks);
    const duration = (Date.now() - startedAt) / 1000;
    try { processor.disconnect(); source.disconnect(); } catch (e) {}
    if (ctx) ctx.close();
    if (stream) stream.getTracks().forEach((t) => t.stop());
    document.getElementById("rec-stop")?.setAttribute("disabled", "disabled");
    document.getElementById("rec-start")?.removeAttribute("disabled");
    setText("rec-dot", "");
    setText("rec-status", duration < 0.4 ? "Too short" : "Recorded", "#e6eaf2");
    setText("rec-timer", fmt(duration * 1000));
    if (duration < 0.4) return;

    const samples = downsample(captured, sampleRate, 16000);
    const url = await toBase64(encodeWav(samples, 16000));
    setText("mic-note", "Uploading to the lab…");
    if (window.dash_clientside && window.dash_clientside.set_props) {
      window.dash_clientside.set_props("mic-result", { value: url });
    } else {
      const el = document.getElementById("mic-result");
      if (el) {
        el.value = url;
        el.dispatchEvent(new Event("input", { bubbles: true }));
      }
    }
  }

  function clear() {
    setText("rec-timer", "00:00");
    setText("rec-status", "Ready", "#e6eaf2");
    setText("mic-note", "");
  }

  document.addEventListener("click", (e) => {
    const startBtn = e.target.closest && e.target.closest("#rec-start");
    if (startBtn) { e.preventDefault(); start(); return; }
    const stopBtn = e.target.closest && e.target.closest("#rec-stop");
    if (stopBtn) { e.preventDefault(); stop(); return; }
    const clearBtn = e.target.closest && e.target.closest("#rec-clear");
    if (clearBtn) { e.preventDefault(); clear(); }
  });
})();