/**
 * Karınca-Frekans TÜBİTAK Projesi — Sadeleştirilmiş İstemci Etkileşim Betiği
 *
 * Destek ve Kaynak Beyanı (TÜBİTAK Şeffaflık Bildirimi):
 *   Bu betik, yapay zeka asistanı (Google Antigravity / Gemini) desteğiyle
 *   geliştirilmiştir.
 */

const state = {
  activeHz: 523.2511306011972,
  activeNote: "Do5",
  activeMidi: 72,
  activePrime: true,
  matrixMode: "midi100",
  selectedCells: [],
  antMatrix: [],
  lastSealed: null,
  lastAco: null,
  replayTimer: null,
};

const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => Array.from(document.querySelectorAll(sel));

/* --- Sekme Geçişi --- */

function switchTab(tabName) {
  if (tabName !== "decode" && typeof stopQrCamera === "function") {
    stopQrCamera();
  }
  $$(".tab").forEach((btn) => {
    const active = btn.dataset.tab === tabName;
    btn.classList.toggle("active", active);
    btn.setAttribute("aria-selected", String(active));
  });
  $$(".panel").forEach((panel) => {
    panel.classList.toggle("active", panel.id === `tab-${tabName}`);
  });
}

$$(".tab").forEach((btn) => {
  btn.addEventListener("click", () => switchTab(btn.dataset.tab));
});

/* --- Aktif Frekansı ve Kadranı Güncelle --- */

function updateActiveFrequency(info) {
  if (!info || !info.hz) return;
  state.activeHz = Number(info.hz);
  state.activeNote = info.note_tr || "—";
  state.activeMidi = info.midi ?? null;
  state.activePrime = Boolean(info.is_prime);

  $("#pillNote").textContent = state.activeNote;
  $("#pillHz").textContent = `${state.activeHz.toFixed(2)} Hz`;
  const pillPrime = $("#pillPrime");
  pillPrime.textContent = state.activePrime ? "Asal" : "Diğer";
  pillPrime.classList.toggle("is-prime", state.activePrime);

  $("#dialNote").textContent = state.activeNote;
  $("#dialHz").textContent = `${state.activeHz.toFixed(2)} Hz`;
  const cents = Number(info.cents_offset || 0);
  $("#dialCents").textContent = `MIDI ${state.activeMidi ?? "—"} · ${cents >= 0 ? "+" : ""}${cents.toFixed(1)} sent`;
  $("#dialPrimeBadge").textContent = `${Math.floor(state.activeHz)} · ${state.activePrime ? "ASAL" : "ASAL DEĞİL"}`;

  // İbre açısı (-50..+50 sent -> -60..+60 derece)
  const clamped = Math.max(-50, Math.min(50, cents));
  const deg = (clamped / 50) * 60;
  $("#needleGroup").setAttribute("transform", `rotate(${deg.toFixed(1)} 140 146)`);

  const needleColor = Math.abs(clamped) <= 8 ? "#ffffff" : "#e85a2a";
  $("#needleLine").setAttribute("stroke", needleColor);

  $("#sealHz").value = state.activeHz.toFixed(2);
  if (state.selectedCells.length <= 1) {
    $("#selectedRepr").textContent = `${state.activeNote} · ${state.activeHz.toFixed(2)} Hz`;
  }

  $$(".freq-cell").forEach((cell) => {
    if (state.selectedCells.length <= 1) {
      cell.classList.toggle("selected", Number(cell.dataset.midi) === Number(state.activeMidi));
    }
  });
}

function renderPitchAnalysis(analysis) {
  const badge = $("#fusionBadge");
  if (!analysis.detected) {
    badge.textContent = "SES ALGILANAMADI";
    $("#yinVal").textContent = "—";
    $("#hpsVal").textContent = "—";
    $("#agreeVal").textContent = "—";
    $("#audioStatus").textContent = "Ses seviyesi yetersiz. Tekrar deneyin.";
    $("#audioStatus").className = "status-msg dark-status error";
    return;
  }

  updateActiveFrequency(analysis);

  const statusLabels = {
    uyumlu: "ÖLÇÜM TAMAMLANDI",
    oktav_koruma: "OKTAV DENGELENDİ",
    tek_model: "ÖLÇÜM TAMAMLANDI",
    sessiz: "SESSİZ",
  };
  badge.textContent = statusLabels[analysis.fusion_status] || "HAZIR";

  $("#yinVal").textContent = analysis.yin_hz ? `${analysis.yin_hz.toFixed(1)} Hz` : "—";
  $("#hpsVal").textContent = analysis.hps_hz ? `${analysis.hps_hz.toFixed(1)} Hz` : "—";
  $("#agreeVal").textContent =
    analysis.agreement_cents !== null ? `${analysis.agreement_cents.toFixed(1)} sent` : "—";

  $("#audioStatus").textContent =
    `${analysis.note_tr} · ${analysis.hz.toFixed(2)} Hz · ` +
    `${analysis.is_prime ? "Asal" : "Asal değil"}`;
  $("#audioStatus").className = "status-msg dark-status ok";
}

function playBase64Wav(b64) {
  if (!b64) return;
  const audio = new Audio(`data:audio/wav;base64,${b64}`);
  audio.play().catch(() => {});
}

/* --- Örnek Nota Çal & Ölç --- */

async function triggerSynth(params) {
  $("#audioStatus").textContent = "Nota çalınıyor...";
  $("#audioStatus").className = "status-msg dark-status";
  try {
    const res = await fetch("/api/audio/synth", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(params),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Nota üretilemedi");
    renderPitchAnalysis(data.analysis);
    playBase64Wav(data.wav_base64);
  } catch (err) {
    $("#audioStatus").textContent = err.message;
    $("#audioStatus").className = "status-msg dark-status error";
  }
}

$$(".chip-dark").forEach((chip) => {
  chip.addEventListener("click", () => {
    triggerSynth({ hz: Number(chip.dataset.hz), seconds: 0.85, harmonics: true });
  });
});

/* --- Tarayıcı Mikrofonu (Canlı Perde Ölçümü + Kayıt) --- */

const NOTE_NAMES_TR = ["Do", "Do#", "Re", "Re#", "Mi", "Fa", "Fa#", "Sol", "Sol#", "La", "La#", "Si"];

function isPrimeInt(n) {
  if (n < 2) return false;
  if (n === 2 || n === 3) return true;
  if (n % 2 === 0 || n % 3 === 0) return false;
  for (let k = 5; k * k <= n; k += 6) {
    if (n % k === 0 || n % (k + 2) === 0) return false;
  }
  return true;
}

function liveAutoCorrelate(buf, sampleRate) {
  const n = buf.length;
  let rms = 0;
  for (let i = 0; i < n; i++) rms += buf[i] * buf[i];
  rms = Math.sqrt(rms / n);
  if (rms < 0.008) return { hz: null, rms };

  const minLag = Math.max(2, Math.floor(sampleRate / 1800));
  const maxLag = Math.min(Math.floor(n / 2), Math.floor(sampleRate / 65));

  // Normalize correlation
  let bestLag = -1;
  let bestCorr = 0;
  for (let lag = minLag; lag <= maxLag; lag++) {
    let sum = 0;
    let normA = 0;
    let normB = 0;
    const len = n - lag;
    for (let i = 0; i < len; i++) {
      const a = buf[i];
      const b = buf[i + lag];
      sum += a * b;
      normA += a * a;
      normB += b * b;
    }
    const corr = sum / (Math.sqrt(normA * normB) + 1e-12);
    if (corr > bestCorr) {
      bestCorr = corr;
      bestLag = lag;
    }
  }
  if (bestLag < 0 || bestCorr < 0.62) return { hz: null, rms };
  return { hz: sampleRate / bestLag, rms };
}

function encodeWavFromFloat32(samples, sampleRate) {
  const buffer = new ArrayBuffer(44 + samples.length * 2);
  const view = new DataView(buffer);
  const writeStr = (offset, str) => {
    for (let i = 0; i < str.length; i++) view.setUint8(offset + i, str.charCodeAt(i));
  };
  writeStr(0, "RIFF");
  view.setUint32(4, 36 + samples.length * 2, true);
  writeStr(8, "WAVE");
  writeStr(12, "fmt ");
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  view.setUint16(22, 1, true);
  view.setUint32(24, sampleRate, true);
  view.setUint32(28, sampleRate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  writeStr(36, "data");
  view.setUint32(40, samples.length * 2, true);

  let offset = 44;
  for (let i = 0; i < samples.length; i++) {
    const s = Math.max(-1, Math.min(1, samples[i]));
    view.setInt16(offset, s < 0 ? s * 0x8000 : s * 0x7fff, true);
    offset += 2;
  }
  return new Blob([buffer], { type: "audio/wav" });
}

let micState = null;

/* --- Canlı Konsantrik Ses Dalgası Görselleştiricisi --- */

const liveWave = {
  canvas: null,
  ctx: null,
  width: 0,
  height: 0,
  phase: 0,
  smoothRms: 0,
  history: [],
  idleRafId: null,
};

function resizeLiveWaveCanvas() {
  const canvas = $("#liveWaveCanvas");
  if (!canvas) return;
  const parent = canvas.parentElement;
  const w = Math.max(240, Math.round(canvas.getBoundingClientRect().width || parent?.clientWidth || 360));
  const h = 112;
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr)) {
    canvas.width = Math.round(w * dpr);
    canvas.height = Math.round(h * dpr);
  }
  const ctx = canvas.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  liveWave.canvas = canvas;
  liveWave.ctx = ctx;
  liveWave.width = w;
  liveWave.height = h;
}

function drawLiveConcentricWave(samples, rms = 0, isRecording = false) {
  if (!liveWave.ctx) resizeLiveWaveCanvas();
  const ctx = liveWave.ctx;
  if (!ctx) return;

  const w = liveWave.width;
  const h = liveWave.height;
  const cy = h * 0.5;

  liveWave.smoothRms += (Math.min(1, rms * 8.5) - liveWave.smoothRms) * (isRecording ? 0.35 : 0.12);
  const energy = isRecording ? Math.max(0.08, liveWave.smoothRms) : 0;
  liveWave.phase += isRecording ? 0.08 + energy * 0.18 : 0.02;

  ctx.clearRect(0, 0, w, h);

  // İnce yatay referans çizgisi
  ctx.beginPath();
  ctx.moveTo(0, cy);
  ctx.lineTo(w, cy);
  ctx.strokeStyle = "rgba(120, 145, 190, 0.16)";
  ctx.lineWidth = 1;
  ctx.stroke();

  if (!isRecording) return;

  // Görseldeki gibi turkuaz -> mavi -> lacivert akan çizgi ses dalgası (halkasız)
  const waveGrad = ctx.createLinearGradient(0, cy, w, cy);
  waveGrad.addColorStop(0, "rgba(72, 209, 188, 0.95)");
  waveGrad.addColorStop(0.38, "rgba(44, 152, 212, 0.95)");
  waveGrad.addColorStop(0.72, "rgba(52, 82, 198, 0.95)");
  waveGrad.addColorStop(1, "rgba(96, 114, 224, 0.9)");

  // Sesi düşük seviyede bile net göstermek için yumuşak kazanç
  let peak = 0;
  if (samples && samples.length) {
    for (let i = 0; i < samples.length; i += 4) {
      const a = Math.abs(samples[i]);
      if (a > peak) peak = a;
    }
  }
  const autoGain = peak > 0.002 ? Math.min(8.0, 0.72 / peak) : 1.0;

  const layers = 4;
  for (let l = 0; l < layers; l++) {
    ctx.beginPath();
    const layerAmp = (l === 0 ? 1.0 : l === 1 ? 0.72 : l === 2 ? 0.48 : 0.28) * (h * 0.42);
    const points = 140;
    for (let i = 0; i <= points; i++) {
      const u = i / points;
      const px = u * w;
      let val = 0;
      if (samples && samples.length) {
        const idx = Math.min(samples.length - 1, Math.floor(u * samples.length));
        const shiftIdx = (idx + l * 14) % samples.length;
        val = (samples[shiftIdx] || 0) * autoGain;
        val = Math.max(-1, Math.min(1, val));
      }
      const env = 0.25 + Math.sin(u * Math.PI) * 0.75;
      const harmonic =
        Math.sin(u * (24 + l * 10) + liveWave.phase * (l % 2 === 0 ? 1.6 : -1.2)) *
        (0.04 + energy * 0.08);
      const py = cy + (val + harmonic) * layerAmp * env;
      if (i === 0) ctx.moveTo(px, py);
      else ctx.lineTo(px, py);
    }
    ctx.strokeStyle = waveGrad;
    ctx.globalAlpha = l === 0 ? 0.98 : l === 1 ? 0.62 : l === 2 ? 0.36 : 0.22;
    ctx.lineWidth = l === 0 ? 2.0 : l === 1 ? 1.25 : 0.9;
    ctx.stroke();
  }
  ctx.globalAlpha = 1;
}

function startIdleLiveWave() {
  const box = $("#liveWaveBox");
  if (box) box.classList.remove("is-recording");
  if (liveWave.idleRafId) {
    cancelAnimationFrame(liveWave.idleRafId);
    liveWave.idleRafId = null;
  }
  if (liveWave.ctx) {
    liveWave.ctx.clearRect(0, 0, liveWave.width, liveWave.height);
  }
}

window.addEventListener("resize", () => {
  resizeLiveWaveCanvas();
  if (!micState) drawLiveConcentricWave(null, 0, false);
});

async function stopBrowserMicAndAnalyze() {
  if (!micState) return;
  const active = micState;
  micState = null;

  if (active.rafId) cancelAnimationFrame(active.rafId);
  try { active.processor.disconnect(); } catch {}
  try { active.analyser.disconnect(); } catch {}
  try { active.source.disconnect(); } catch {}
  try { active.gain.disconnect(); } catch {}
  active.stream.getTracks().forEach((t) => t.stop());
  $("#levelBar").style.width = "0%";
  startIdleLiveWave();

  const btn = $("#btnBrowserMic");
  btn.classList.remove("recording");
  btn.querySelector("span").textContent = "MİKROFON";

  const totalLen = active.chunks.reduce((acc, c) => acc + c.length, 0);
  const sampleRate = active.ctx.sampleRate;
  try { await active.ctx.close(); } catch {}

  if (totalLen < 2048) {
    $("#audioStatus").textContent = "Kayıt çok kısa. Tekrar deneyin.";
    $("#audioStatus").className = "status-msg dark-status error";
    return;
  }

  const merged = new Float32Array(totalLen);
  let pos = 0;
  for (const c of active.chunks) {
    merged.set(c, pos);
    pos += c.length;
  }

  const wavBlob = encodeWavFromFloat32(merged, sampleRate);
  const formData = new FormData();
  formData.append("file", wavBlob, "kayit.wav");

  $("#audioStatus").textContent = "Frekans hesaplanıyor...";
  $("#audioStatus").className = "status-msg dark-status";
  try {
    const res = await fetch("/api/audio/analyze", { method: "POST", body: formData });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Analiz hatası");
    renderPitchAnalysis(data.analysis);
  } catch (err) {
    $("#audioStatus").textContent = `Analiz hatası: ${err.message}`;
    $("#audioStatus").className = "status-msg dark-status error";
  }
}

$("#btnBrowserMic").addEventListener("click", async () => {
  if (micState) {
    await stopBrowserMicAndAnalyze();
    return;
  }

  const btn = $("#btnBrowserMic");
  $("#audioStatus").textContent = "Mikrofon açılıyor...";
  $("#audioStatus").className = "status-msg dark-status";

  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
    $("#audioStatus").textContent = "Tarayıcı mikrofonu desteklenmiyor. Sistem Sesi düğmesini deneyin.";
    $("#audioStatus").className = "status-msg dark-status error";
    return;
  }

  try {
    let stream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          echoCancellation: false,
          noiseSuppression: false,
          autoGainControl: false,
        },
      });
    } catch {
      // Bazı mikrofon sürücüleri ek kısıtlamaları reddedebilir; sade moda geç
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    }
    const ctx = new (window.AudioContext || window.webkitAudioContext)();
    if (ctx.state === "suspended") await ctx.resume();

    const source = ctx.createMediaStreamSource(stream);
    const analyser = ctx.createAnalyser();
    analyser.fftSize = 2048;

    const processor = ctx.createScriptProcessor(4096, 1, 1);
    const gain = ctx.createGain();
    gain.gain.value = 0; // Yankı / ötme engelleme

    const chunks = [];
    const maxSamples = ctx.sampleRate * 4; // Son 4 saniyeyi sakla
    let stored = 0;

    processor.onaudioprocess = (ev) => {
      const input = ev.inputBuffer.getChannelData(0);
      const copy = new Float32Array(input);
      chunks.push(copy);
      stored += copy.length;
      while (stored > maxSamples && chunks.length > 1) {
        stored -= chunks.shift().length;
      }
    };

    source.connect(analyser);
    source.connect(processor);
    processor.connect(gain);
    gain.connect(ctx.destination);

    const timeBuf = new Float32Array(analyser.fftSize);
    btn.classList.add("recording");
    btn.querySelector("span").textContent = "DURDUR";
    $("#fusionBadge").textContent = "CANLI DİNLEME";
    $("#audioStatus").textContent = "Bir nota çalın veya söyleyin, bitince DURDUR'a basın.";
    const waveBox = $("#liveWaveBox");
    if (waveBox) waveBox.classList.add("is-recording");
    resizeLiveWaveCanvas();
    if (liveWave.idleRafId) {
      cancelAnimationFrame(liveWave.idleRafId);
      liveWave.idleRafId = null;
    }

    micState = { stream, ctx, source, analyser, processor, gain, chunks, rafId: null };

    const tick = () => {
      if (!micState) return;
      analyser.getFloatTimeDomainData(timeBuf);
      const { hz, rms } = liveAutoCorrelate(timeBuf, ctx.sampleRate);
      const pct = Math.min(100, Math.round(rms * 420));
      $("#levelBar").style.width = `${pct}%`;
      drawLiveConcentricWave(timeBuf, rms, true);

      if (hz && hz >= 55 && hz <= 1800) {
        const midiExact = 69 + 12 * Math.log2(hz / 440);
        const midi = Math.round(midiExact);
        const refHz = 440 * Math.pow(2, (midi - 69) / 12);
        const cents = 1200 * Math.log2(hz / refHz);
        const noteTr = `${NOTE_NAMES_TR[((midi % 12) + 12) % 12]}${Math.floor(midi / 12) - 1}`;
        updateActiveFrequency({
          hz,
          note_tr: noteTr,
          midi,
          cents_offset: cents,
          is_prime: isPrimeInt(Math.floor(hz)),
        });
      }
      micState.rafId = requestAnimationFrame(tick);
    };
    micState.rafId = requestAnimationFrame(tick);
  } catch (err) {
    $("#levelBar").style.width = "0%";
    btn.classList.remove("recording");
    btn.querySelector("span").textContent = "MİKROFON";
    let reason = err.name || err.message;
    if (err.name === "NotAllowedError") reason = "mikrofon izni reddedildi";
    else if (err.name === "NotFoundError") reason = "mikrofon cihazı bulunamadı";
    else if (err.name === "NotReadableError") reason = "mikrofon başka bir uygulama tarafından kullanılıyor";
    $("#audioStatus").textContent =
      `Mikrofon açılamadı (${reason}). Tarayıcı mikrofon iznini kontrol edin veya Sistem Sesi düğmesini kullanın.`;
    $("#audioStatus").className = "status-msg dark-status error";
    startIdleLiveWave();
  }
});

$("#btnPyMic").addEventListener("click", async () => {
  const btn = $("#btnPyMic");
  btn.disabled = true;
  $("#fusionBadge").textContent = "KAYIT ALINIYOR";
  $("#audioStatus").textContent = "Sistem mikrofonundan 2 saniye kayıt alınıyor...";
  $("#audioStatus").className = "status-msg dark-status";
  try {
    const res = await fetch("/api/audio/record", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ seconds: 2.0 }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Kayıt hatası");
    renderPitchAnalysis(data.analysis);
  } catch (err) {
    $("#audioStatus").textContent = err.message;
    $("#audioStatus").className = "status-msg dark-status error";
  } finally {
    btn.disabled = false;
  }
});

$("#wavInput").addEventListener("change", async (e) => {
  const file = e.target.files?.[0];
  if (!file) return;
  $("#audioStatus").textContent = `'${file.name}' okunuyor...`;
  $("#audioStatus").className = "status-msg dark-status";
  try {
    const formData = new FormData();
    formData.append("file", file);
    const res = await fetch("/api/audio/analyze", { method: "POST", body: formData });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Dosya okunamadı");
    renderPitchAnalysis(data.analysis);
  } catch (err) {
    $("#audioStatus").textContent = err.message;
    $("#audioStatus").className = "status-msg dark-status error";
  } finally {
    e.target.value = "";
  }
});

/* --- 10x10 Asal Frekans Matrisi --- */

function syncMultiFreqDisplay() {
  const multi = state.selectedCells;
  const clearBtn = $("#btnClearMulti");
  const infoBox = $("#sealMultiInfo");
  if (multi.length > 1) {
    clearBtn.hidden = false;
    $("#selectedRepr").textContent =
      multi.map((c) => `${c.note_tr} · ${c.freq_int} Hz`).join("  |  ");
    infoBox.hidden = false;
    infoBox.textContent =
      `Eklenen notalar: ` + multi.map((c) => `${c.note_tr} · ${c.hz.toFixed(1)} Hz`).join(", ");
  } else {
    clearBtn.hidden = true;
    infoBox.hidden = true;
  }
}

async function loadFreqMatrix(mode = state.matrixMode) {
  state.matrixMode = mode;
  state.selectedCells = [];
  syncMultiFreqDisplay();

  $("#modeMidi100").classList.toggle("active-chip", mode === "midi100");
  $("#modeHarmonics").classList.toggle("active-chip", mode === "harmonics");
  $("#dlMatrixPng").href = `/api/matrix/freq/png?mode=${mode}`;
  $("#dlMatrixSvg").href = `/api/matrix/freq/svg?mode=${mode}`;
  $("#dlMatrixCsv").href = `/api/matrix/freq/csv?mode=${mode}`;

  const res = await fetch(`/api/matrix/freq?mode=${mode}`);
  const data = await res.json();
  $("#freqMatrixStats").textContent =
    `${data.prime_count} asal · ${data.composite_count} asal değil`;

  const grid = $("#freqGrid");
  grid.innerHTML = "";
  for (const row of data.grid) {
    for (const cell of row) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = `freq-cell ${cell.is_prime ? "prime" : "composite"}`;
      btn.dataset.midi = String(cell.midi);
      btn.dataset.rc = `${cell.row},${cell.col}`;
      btn.title = `${cell.note_tr} · ${cell.hz.toFixed(2)} Hz · ${cell.is_prime ? "Asal" : "Asal Değil"}`;
      btn.innerHTML = `<span class="fc-note">${cell.note_tr}</span><span class="fc-hz">${cell.freq_int}</span>`;
      if (mode === "midi100" && cell.midi === state.activeMidi) btn.classList.add("selected");

      btn.addEventListener("click", (ev) => {
        const isMulti = $("#multiSelectToggle").checked || ev.shiftKey;
        if (isMulti) {
          const idx = state.selectedCells.findIndex((x) => x.row === cell.row && x.col === cell.col);
          if (idx >= 0) {
            state.selectedCells.splice(idx, 1);
            btn.classList.remove("selected");
          } else if (state.selectedCells.length < 10) {
            state.selectedCells.push(cell);
            btn.classList.add("selected");
          }
          if (state.selectedCells.length > 0) {
            const first = state.selectedCells[0];
            updateActiveFrequency({
              hz: first.hz,
              note_tr: first.note_tr,
              midi: first.midi,
              cents_offset: 0,
              is_prime: first.is_prime,
            });
            $$(".freq-cell").forEach((el) => {
              const rc = el.dataset.rc;
              el.classList.toggle("selected", state.selectedCells.some((x) => `${x.row},${x.col}` === rc));
            });
          }
          syncMultiFreqDisplay();
        } else {
          state.selectedCells = [cell];
          syncMultiFreqDisplay();
          updateActiveFrequency({
            hz: cell.hz,
            note_tr: cell.note_tr,
            midi: cell.midi,
            cents_offset: 0,
            is_prime: cell.is_prime,
          });
          $$(".freq-cell").forEach((el) => {
            el.classList.toggle("selected", el.dataset.rc === `${cell.row},${cell.col}`);
          });
        }
        triggerSynth({ hz: cell.hz, seconds: 0.5, harmonics: mode !== "harmonics" });
      });
      grid.appendChild(btn);
    }
  }
}

$("#modeMidi100").addEventListener("click", () => loadFreqMatrix("midi100"));
$("#modeHarmonics").addEventListener("click", () => loadFreqMatrix("harmonics"));
$("#btnClearMulti").addEventListener("click", () => {
  state.selectedCells = [];
  syncMultiFreqDisplay();
  $$(".freq-cell").forEach((el) => el.classList.remove("selected"));
});

$("#quickWordInput").addEventListener("input", (e) => {
  $("#sealMessage").value = e.target.value;
});

$("#sealMessage").addEventListener("input", (e) => {
  $("#quickWordInput").value = e.target.value;
});

$("#btnQuickSealWord").addEventListener("click", async () => {
  const txt = $("#quickWordInput").value.trim();
  if (!txt) {
    $("#quickWordInput").focus();
    return;
  }
  $("#sealMessage").value = txt;
  $("#sealHz").value = state.activeHz.toFixed(2);
  switchTab("seal");
  await sealMessageToQR();
});

/* --- 6x8 Karınca Matrisi --- */

async function loadAntMatrix() {
  const res = await fetch("/api/matrix/ant");
  const data = await res.json();
  state.antMatrix = data.matrix;
  renderAntGrid(null, []);
}

function renderAntGrid(pheromoneGrid, pathCoords, highlightIndex = -1) {
  const grid = $("#antGrid");
  grid.innerHTML = "";
  const visitedSet = new Set(pathCoords.map(([r, c]) => `${r},${c}`));

  for (let r = 0; r < 6; r++) {
    for (let c = 0; c < 8; c++) {
      const div = document.createElement("div");
      div.className = "ant-cell";
      const key = `${r + 1},${c + 1}`;
      if (visitedSet.has(key)) div.classList.add("visited");

      const p = pheromoneGrid ? pheromoneGrid[r][c] : 0;
      if (p > 0.08) {
        div.style.background = `rgba(232, 90, 42, ${(0.08 + 0.34 * p).toFixed(2)})`;
      }

      if (highlightIndex >= 0 && pathCoords[highlightIndex]) {
        const [hr, hc] = pathCoords[highlightIndex];
        if (hr === r + 1 && hc === c + 1) div.classList.add("active-step");
      }

      const rawChar = state.antMatrix[r]?.[c] ?? "";
      const ch = rawChar === " " ? "␣" : rawChar;
      div.innerHTML = `<span class="ac-char">${ch}</span><span class="ac-coord">${r + 1},${c + 1}</span>`;
      grid.appendChild(div);
    }
  }
  drawAntArrows(pathCoords, highlightIndex >= 0 ? highlightIndex + 1 : pathCoords.length);
}

function drawAntArrows(pathCoords, count) {
  const svg = $("#antOverlay");
  svg.innerHTML = "";
  if (!pathCoords || pathCoords.length === 0) return;

  const limit = Math.min(count, pathCoords.length);
  let content = `
    <defs>
      <marker id="antArrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse">
        <path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="#ffffff" />
      </marker>
    </defs>
  `;

  const coordToXY = ([r, c]) => [(c - 0.5) * 100, (r - 0.5) * 100];

  for (let i = 0; i < limit - 1; i++) {
    const [x1, y1] = coordToXY(pathCoords[i]);
    const [x2, y2] = coordToXY(pathCoords[i + 1]);
    if (x1 === x2 && y1 === y2) continue;
    const dx = x2 - x1;
    const dy = y2 - y1;
    const len = Math.hypot(dx, dy) || 1;
    const sx = x1 + (dx / len) * 22;
    const sy = y1 + (dy / len) * 22;
    const ex = x2 - (dx / len) * 24;
    const ey = y2 - (dy / len) * 24;
    content += `<line x1="${sx}" y1="${sy}" x2="${ex}" y2="${ey}" stroke="#ffffff" stroke-width="1.8" opacity="0.78" marker-end="url(#antArrow)" />`;
  }

  for (let i = 0; i < limit; i++) {
    const [x, y] = coordToXY(pathCoords[i]);
    const isEndpoint = i === 0 || i === pathCoords.length - 1;
    const fill = isEndpoint ? "#e85a2a" : "#ffffff";
    const fg = isEndpoint ? "#ffffff" : "#181818";
    content += `
      <circle cx="${x + 28}" cy="${y - 26}" r="11" fill="${fill}" />
      <text x="${x + 28}" y="${y - 22}" text-anchor="middle" fill="${fg}" font-family="Montserrat, sans-serif" font-size="10.5" font-weight="700">${i + 1}</text>
    `;
  }

  svg.innerHTML = content;
}

function replayAntAnimation() {
  if (!state.lastSealed || !state.lastAco) return;
  if (state.replayTimer) clearInterval(state.replayTimer);

  const coords = state.lastSealed.cipher_detail.path_coords;
  const grid = state.lastAco.pheromone_grid;
  let step = 0;
  renderAntGrid(grid, coords, 0);
  state.replayTimer = setInterval(() => {
    step += 1;
    if (step >= coords.length) {
      clearInterval(state.replayTimer);
      state.replayTimer = null;
      renderAntGrid(grid, coords, -1);
      return;
    }
    renderAntGrid(grid, coords, step);
  }, 340);
}

$("#btnReplayAnt").addEventListener("click", replayAntAnimation);

/* --- Şifrele ve QR Oluştur --- */

async function sealMessageToQR() {
  const message = $("#sealMessage").value.trim();
  const keyword = $("#sealKeyword").value.trim();
  const freq_hz = Number($("#sealHz").value);
  const bind_midi_lock = $("#bindMidiLock").checked;

  if (!message || !keyword || !freq_hz || freq_hz <= 0) {
    $("#sealStatus").textContent = "Lütfen metin, anahtar kelime ve frekans girin.";
    $("#sealStatus").className = "status-msg error";
    return;
  }

  const btn = $("#btnSealQR");
  btn.disabled = true;
  $("#sealStatus").textContent = "Oluşturuluyor...";
  $("#sealStatus").className = "status-msg";

  const extra_freqs_hz =
    state.selectedCells.length > 1 ? state.selectedCells.slice(1).map((c) => c.hz) : [];

  try {
    const res = await fetch("/api/qr/seal", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        message,
        keyword,
        freq_hz,
        extra_freqs_hz,
        matrix_mode: state.matrixMode,
        bind_midi_lock,
      }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Şifreleme hatası");

    const pkg = data.package;
    const aco = data.aco;
    state.lastSealed = pkg;
    state.lastAco = aco;

    $("#qrResultCard").hidden = false;
    $("#qrImg").src = `data:image/png;base64,${pkg.qr_png_base64}`;
    $("#outCipherText").textContent = pkg.cipher_text;
    const extraNote =
      pkg.extra_freqs_hz && pkg.extra_freqs_hz.length ? ` + ${pkg.extra_freqs_hz.length} nota` : "";
    $("#outFreqSummary").textContent =
      `${pkg.note_tr} · ${pkg.freq_hz.toFixed(2)} Hz${extraNote}`;
    $("#outPathHash").textContent = pkg.path_hash;
    $("#outEnvelope").value = pkg.envelope;
    $("#qrLockBadge").textContent = pkg.bind_midi_lock ? `${pkg.note_tr} kilitli` : "Anahtar kilitli";

    renderAntGrid(aco.pheromone_grid, pkg.cipher_detail.path_coords);
    $("#acoBar").innerHTML =
      `<span>Adım sayısı: ${pkg.cipher_detail.steps.length}</span>` +
      `<span>Rota uzunluğu: ${aco.best_length} birim</span>`;

    const tbody = $("#mathStepsBody");
    tbody.innerHTML = pkg.cipher_detail.steps
      .map(
        (s) => `
        <tr>
          <td>${s.index}</td>
          <td><strong>${s.source_display}</strong></td>
          <td>(${s.source_coord[0]}, ${s.source_coord[1]})</td>
          <td>${s.key_char}</td>
          <td>+${s.key_shift}</td>
          <td>+${s.freq_row_shift}, +${s.freq_col_shift}</td>
          <td><code>${s.row_formula}</code></td>
          <td><code>${s.col_formula}</code></td>
          <td><strong>${s.target_display}</strong> (${s.target_coord[0]},${s.target_coord[1]})</td>
        </tr>`
      )
      .join("");

    $("#sealStatus").textContent = "QR kod hazır.";
    $("#sealStatus").className = "status-msg ok";
  } catch (err) {
    $("#sealStatus").textContent = err.message;
    $("#sealStatus").className = "status-msg error";
  } finally {
    btn.disabled = false;
  }
}

$("#btnSealQR").addEventListener("click", sealMessageToQR);

function downloadBlob(blob, filename) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

$("#btnDownloadQRPng").addEventListener("click", () => {
  if (!state.lastSealed) return;
  const bin = atob(state.lastSealed.qr_png_base64);
  const arr = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) arr[i] = bin.charCodeAt(i);
  downloadBlob(new Blob([arr], { type: "image/png" }), "sifreli_qr.png");
});

$("#btnDownloadQRSvg").addEventListener("click", () => {
  if (!state.lastSealed) return;
  downloadBlob(new Blob([state.lastSealed.qr_svg], { type: "image/svg+xml" }), "sifreli_qr.svg");
});

$("#btnCopyEnvelope").addEventListener("click", async () => {
  if (!state.lastSealed) return;
  try {
    await navigator.clipboard.writeText(state.lastSealed.envelope);
    $("#sealStatus").textContent = "Kopyalandı.";
    $("#sealStatus").className = "status-msg ok";
  } catch {
    $("#outEnvelope").select();
    document.execCommand("copy");
  }
});

async function downloadVisualization(endpoint, filename) {
  const message = $("#sealMessage").value.trim();
  const keyword = $("#sealKeyword").value.trim();
  const freq_hz = Number($("#sealHz").value) || null;
  const res = await fetch(endpoint, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message, keyword, freq_hz }),
  });
  if (!res.ok) return;
  const blob = await res.blob();
  downloadBlob(blob, filename);
}

$("#btnDownloadTrailPng").addEventListener("click", () =>
  downloadVisualization("/api/visualize/ant-trail", "karinca_yolu_6x8.png")
);
$("#btnDownloadSecretPng").addEventListener("click", () =>
  downloadVisualization("/api/visualize/secret-path", "karinca_iz_deseni.png")
);

/* --- QR Çözümleme --- */

function renderDecoded(opened) {
  $("#decodedEmpty").hidden = true;
  $("#decodedContent").hidden = false;
  $("#decOutMessage").textContent = opened.original_message;
  const extraTxt =
    opened.extra_freqs_hz && opened.extra_freqs_hz.length ? ` + ${opened.extra_freqs_hz.length}` : "";
  $("#decOutHz").textContent = `${opened.freq_hz.toFixed(2)} Hz${extraTxt}`;
  $("#decOutNote").textContent = opened.note_tr;
  $("#decOutPrime").textContent = opened.is_prime ? "Asal" : "Asal değil";
  $("#decOutMidi").textContent = `MIDI ${opened.midi}`;
  $("#decOutIntegrity").textContent = opened.integrity_verified ? "Geçerli" : "Uyuşmazlık";
  $("#decOutHash").textContent = opened.path_hash;

  $("#decStepsBody").innerHTML = opened.decrypt_detail.steps
    .map(
      (s) => `
      <tr>
        <td>${s.index}</td>
        <td><strong>${s.source_display}</strong></td>
        <td>(${s.source_coord[0]}, ${s.source_coord[1]})</td>
        <td><code>${s.row_formula}</code></td>
        <td><code>${s.col_formula}</code></td>
        <td><strong>${s.target_display}</strong></td>
      </tr>`
    )
    .join("");
}

$("#btnLoadLastQR").addEventListener("click", () => {
  if (!state.lastSealed) {
    $("#decodeStatus").textContent = "Önce QR oluşturun.";
    $("#decodeStatus").className = "status-msg error";
    return;
  }
  $("#decEnvelope").value = state.lastSealed.envelope;
  $("#decKeyword").value = $("#sealKeyword").value;
  if (state.lastSealed.bind_midi_lock) {
    $("#decFreqLock").value = state.lastSealed.freq_hz.toFixed(2);
  }
  $("#decodeStatus").textContent = "Son üretilen kod aktarıldı.";
  $("#decodeStatus").className = "status-msg ok";
});

$("#btnPullDetectedFreq").addEventListener("click", () => {
  $("#decFreqLock").value = state.activeHz.toFixed(2);
});

$("#btnOpenEnvelope").addEventListener("click", async () => {
  const envelope = $("#decEnvelope").value.trim();
  const keyword = $("#decKeyword").value.trim();
  const rawFreq = $("#decFreqLock").value.trim();
  const freq_hz = rawFreq ? Number(rawFreq) : null;

  $("#decodeStatus").textContent = "Çözülüyor...";
  $("#decodeStatus").className = "status-msg";
  try {
    const res = await fetch("/api/qr/open", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ envelope, keyword, freq_hz }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "QR çözülemedi");
    renderDecoded(data.opened);
    $("#decodeStatus").textContent = "Çözüldü.";
    $("#decodeStatus").className = "status-msg ok";
  } catch (err) {
    $("#decodeStatus").textContent = err.message;
    $("#decodeStatus").className = "status-msg error";
  }
});

$("#qrImageInput").addEventListener("change", async (e) => {
  const file = e.target.files?.[0];
  if (!file) return;
  const keyword = $("#decKeyword").value.trim();
  const rawFreq = $("#decFreqLock").value.trim();

  const formData = new FormData();
  formData.append("file", file);
  formData.append("keyword", keyword);
  if (rawFreq) formData.append("freq_hz", rawFreq);

  $("#decodeStatus").textContent = "Görsel okunuyor...";
  $("#decodeStatus").className = "status-msg";
  try {
    const res = await fetch("/api/qr/decode-image", { method: "POST", body: formData });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Görsel okunamadı");
    $("#decEnvelope").value = data.envelope;
    renderDecoded(data.opened);
    $("#decodeStatus").textContent = "QR görseli çözüldü.";
    $("#decodeStatus").className = "status-msg ok";
  } catch (err) {
    $("#decodeStatus").textContent = err.message;
    $("#decodeStatus").className = "status-msg error";
  } finally {
    e.target.value = "";
  }
});

/* --- Kamera ile Canlı QR Okutma --- */

let qrCameraStream = null;
let qrScanTimer = null;
let qrScanBusy = false;

function stopQrCamera() {
  if (qrScanTimer) {
    clearInterval(qrScanTimer);
    qrScanTimer = null;
  }
  qrScanBusy = false;
  if (qrCameraStream) {
    qrCameraStream.getTracks().forEach((track) => track.stop());
    qrCameraStream = null;
  }
  const video = $("#cameraVideo");
  if (video) video.srcObject = null;
  const box = $("#cameraScanner");
  if (box) box.hidden = true;
}

async function decodeEnvelopeText(envelopeText) {
  $("#decEnvelope").value = envelopeText;
  const keyword = $("#decKeyword").value.trim();
  const rawFreq = $("#decFreqLock").value.trim();
  const freq_hz = rawFreq ? Number(rawFreq) : null;

  const res = await fetch("/api/qr/open", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ envelope: envelopeText, keyword, freq_hz }),
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.detail || "QR okundu ancak anahtar kelime veya frekans hatalı.");
  }
  renderDecoded(data.opened);
  $("#decodeStatus").textContent = "QR kamera ile okundu ve çözüldü.";
  $("#decodeStatus").className = "status-msg ok";
}

async function startQrCamera() {
  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
    $("#decodeStatus").textContent = "Bu tarayıcı kameraya erişimi desteklemiyor. QR görseli yükleyebilirsiniz.";
    $("#decodeStatus").className = "status-msg error";
    return;
  }

  stopQrCamera();
  const box = $("#cameraScanner");
  const video = $("#cameraVideo");
  const hint = $("#cameraHint");

  try {
    qrCameraStream = await navigator.mediaDevices.getUserMedia({
      video: { facingMode: { ideal: "environment" } },
      audio: false,
    });
    video.srcObject = qrCameraStream;
    await video.play();
    box.hidden = false;
    hint.textContent = "QR kodu karenin içine hizalayın.";
    $("#decodeStatus").textContent = "Kamera açık, QR kod aranıyor...";
    $("#decodeStatus").className = "status-msg";
  } catch (err) {
    stopQrCamera();
    $("#decodeStatus").textContent = `Kamera açılamadı (${err.message || "izin verilmedi"}).`;
    $("#decodeStatus").className = "status-msg error";
    return;
  }

  const canvas = document.createElement("canvas");
  const ctx = canvas.getContext("2d", { willReadFrequently: true });
  const detector = "BarcodeDetector" in window ? new window.BarcodeDetector({ formats: ["qr_code"] }) : null;

  qrScanTimer = setInterval(async () => {
    if (qrScanBusy || !qrCameraStream || video.readyState < 2) return;
    qrScanBusy = true;
    try {
      // 1) Tarayıcı destekliyorsa yerel BarcodeDetector (hızlı, sıfır trafik)
      if (detector) {
        const codes = await detector.detect(video);
        if (codes.length && codes[0].rawValue) {
          const text = codes[0].rawValue.trim();
          stopQrCamera();
          try {
            await decodeEnvelopeText(text);
          } catch (err) {
            $("#decodeStatus").textContent = err.message;
            $("#decodeStatus").className = "status-msg error";
          }
          return;
        }
      } else {
        // 2) Safari / Firefox yedeği: kareyi sunucudaki OpenCV QR okuyucuya gönder
        const w = Math.min(720, video.videoWidth || 640);
        const h = Math.round(((video.videoHeight || 480) / (video.videoWidth || 640)) * w);
        canvas.width = w;
        canvas.height = h;
        ctx.drawImage(video, 0, 0, w, h);

        const blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.85));
        if (!blob) return;

        const formData = new FormData();
        formData.append("file", blob, "frame.jpg");
        formData.append("keyword", $("#decKeyword").value.trim());
        const rawFreq = $("#decFreqLock").value.trim();
        if (rawFreq) formData.append("freq_hz", rawFreq);

        const res = await fetch("/api/qr/decode-image", { method: "POST", body: formData });
        if (res.ok) {
          const data = await res.json();
          stopQrCamera();
          $("#decEnvelope").value = data.envelope;
          renderDecoded(data.opened);
          $("#decodeStatus").textContent = "QR kamera ile okundu ve çözüldü.";
          $("#decodeStatus").className = "status-msg ok";
        } else if (res.status === 400) {
          const data = await res.json().catch(() => ({}));
          if (data.detail && !data.detail.includes("bulunamadı")) {
            stopQrCamera();
            $("#decodeStatus").textContent = data.detail;
            $("#decodeStatus").className = "status-msg error";
          }
        }
      }
    } catch {
      // Tek karede okunamadıysa aramaya devam et
    } finally {
      qrScanBusy = false;
    }
  }, detector ? 250 : 650);
}

$("#btnScanCamera").addEventListener("click", startQrCamera);
$("#btnStopCamera").addEventListener("click", () => {
  stopQrCamera();
  $("#decodeStatus").textContent = "Kamera kapatıldı.";
  $("#decodeStatus").className = "status-msg";
});

/* --- Analiz ve Kütüphaneler --- */

async function runSecurityCompare() {
  const message = $("#sealMessage").value.trim() || "MATEMATİK";
  const keyword = $("#sealKeyword").value.trim() || "KRİPTOKARINCA";
  const freq_hz = Number($("#sealHz").value) || 523.25;

  const btn = $("#btnRunSecurity");
  btn.disabled = true;
  try {
    const res = await fetch("/api/security/compare", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message, keyword, freq_hz }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Karşılaştırma hatası");

    const rep = data.report;
    $("#secMetrics").hidden = false;
    $("#secCaesarEnt").textContent = `${rep.models.caesar.entropy} bit`;
    $("#secCaesarCt").textContent = rep.models.caesar.ciphertext;
    $("#secAntEnt").textContent = `${rep.models.ant_freq.entropy} bit`;
    $("#secAntCt").textContent = rep.models.ant_freq.ciphertext;
    $("#secFreqAval").textContent = `%${rep.avalanche.one_semitone_freq_change_pct}`;
    $("#secKeyAval").textContent = `Anahtar değişimi: %${rep.avalanche.one_char_key_change_pct}`;
    $("#secChartImg").src = `data:image/png;base64,${data.chart_png_base64}`;
    $("#secKeyspace").innerHTML =
      `<strong>Anahtar Kapasitesi</strong><br/>` +
      `Sezar: ${rep.keyspace.caesar} · ` +
      `Karınca-Frekans: ${rep.keyspace.ant_matrix}`;
  } finally {
    btn.disabled = false;
  }
}

const btnRunSec = $("#btnRunSecurity");
if (btnRunSec) btnRunSec.addEventListener("click", runSecurityCompare);

async function loadHealthInfo() {
  const res = await fetch("/api/health");
  const data = await res.json();
  $("#libList").innerHTML = data.project.libraries
    .map((lib) => `<li><strong>${lib.name}</strong> — ${lib.purpose}</li>`)
    .join("");
}

/* --- Arka Plan Akustik Dalga Çizimi --- */

function initWaveBackground() {
  const canvas = document.getElementById("waveCanvas");
  if (!canvas) return;
  const ctx = canvas.getContext("2d");
  if (!ctx) return;

  const reduceMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  let width = 0;
  let height = 0;
  let phase = 0;

  function resize() {
    const dpr = Math.min(window.devicePixelRatio || 1, 1.5);
    width = window.innerWidth;
    height = window.innerHeight;
    canvas.width = Math.floor(width * dpr);
    canvas.height = Math.floor(height * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }

  function draw(t) {
    ctx.clearRect(0, 0, width, height);
    const cx = width * 0.52;
    const cy = height * 0.48;
    const baseRadius = Math.min(width, height) * 0.34;

    // İnce akışkan eliptik / harmonik ses halkaları (yüklü görsele benzer yumuşak mavi-gri doku)
    for (let i = 0; i < 26; i++) {
      const k = i / 26;
      const angle = k * Math.PI * 2 + t * 0.08;
      const rx = baseRadius * (0.45 + 0.85 * Math.sin(k * Math.PI + t * 0.05) ** 2);
      const ry = baseRadius * (0.28 + 0.62 * Math.cos(k * Math.PI * 1.5 - t * 0.04) ** 2);
      const ox = cx + Math.cos(angle * 0.8) * baseRadius * 0.32;
      const oy = cy + Math.sin(angle * 1.1) * baseRadius * 0.22;

      ctx.beginPath();
      const steps = 64;
      for (let s = 0; s <= steps; s++) {
        const theta = (s / steps) * Math.PI * 2;
        const warp =
          1 +
          0.16 * Math.sin(theta * 3 + t * 0.4 + i * 0.45) +
          0.09 * Math.cos(theta * 5 - t * 0.3 + i * 0.25);
        const px = ox + Math.cos(theta + angle * 0.5) * rx * warp;
        const py = oy + Math.sin(theta + angle * 0.5) * ry * warp;
        if (s === 0) ctx.moveTo(px, py);
        else ctx.lineTo(px, py);
      }
      ctx.closePath();

      const isBlue = i % 3 !== 0;
      ctx.strokeStyle = isBlue
        ? `rgba(74, 128, 184, ${(0.04 + 0.045 * Math.sin(k * Math.PI)).toFixed(3)})`
        : `rgba(52, 64, 82, ${(0.03 + 0.03 * Math.cos(k * Math.PI * 2)).toFixed(3)})`;
      ctx.lineWidth = isBlue ? 1.1 : 0.85;
      ctx.stroke();
    }

    // Yatay, çok hafif uzanan sinüs ses dalgası izleri
    for (let w = 0; w < 9; w++) {
      ctx.beginPath();
      const yBase = height * (0.16 + w * 0.085);
      const amp = 20 + (w % 3) * 14;
      const freq = 0.0022 + w * 0.00035;
      for (let x = 0; x <= width; x += 18) {
        const y =
          yBase +
          Math.sin(x * freq + t * 0.5 + w * 0.9) * amp +
          Math.cos(x * freq * 2.1 - t * 0.3 + w) * (amp * 0.38);
        if (x === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      }
      ctx.strokeStyle =
        w % 2 === 0
          ? `rgba(82, 134, 188, 0.065)`
          : `rgba(60, 72, 92, 0.045)`;
      ctx.lineWidth = 1.0;
      ctx.stroke();
    }
  }

  resize();
  window.addEventListener("resize", () => {
    resize();
    if (reduceMotion) draw(0);
  });

  if (reduceMotion) {
    draw(0);
    return;
  }

  function frame() {
    phase += 0.012;
    draw(phase);
    requestAnimationFrame(frame);
  }
  requestAnimationFrame(frame);
}

/* --- Hakkımızda Penceresi --- */

function initAboutModal() {
  const modal = $("#aboutModal");
  const openBtn = $("#btnAbout");
  const closeBtn = $("#btnCloseAbout");
  if (!modal || !openBtn || !closeBtn) return;

  const close = () => {
    modal.hidden = true;
  };
  openBtn.addEventListener("click", () => {
    modal.hidden = false;
  });
  closeBtn.addEventListener("click", close);
  modal.addEventListener("click", (ev) => {
    if (ev.target === modal) close();
  });
  document.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape" && !modal.hidden) close();
  });
}

function initSourcesModal() {
  const modal = $("#sourcesModal");
  const openBtn = $("#btnSources");
  const closeBtn = $("#btnCloseSources");
  if (!modal || !openBtn || !closeBtn) return;

  const close = () => {
    modal.hidden = true;
  };
  openBtn.addEventListener("click", () => {
    modal.hidden = false;
  });
  closeBtn.addEventListener("click", close);
  modal.addEventListener("click", (ev) => {
    if (ev.target === modal) close();
  });
  document.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape" && !modal.hidden) close();
  });
}

/* --- Geliştirici Görünmez Basılı-Tut Dalga Testi --- */

function initDevWaveHoldButton() {
  const btn = $("#btnDevWave");
  if (!btn) return;

  let devRafId = null;
  let devTick = 0;
  const fakeBuf = new Float32Array(512);

  const stopDevWave = () => {
    if (!devRafId) return;
    cancelAnimationFrame(devRafId);
    devRafId = null;
    if (!micState) {
      $("#levelBar").style.width = "0%";
      $("#fusionBadge").textContent = "SES ÖLÇÜMÜ";
      startIdleLiveWave();
    }
  };

  const startDevWave = (ev) => {
    if (ev && ev.cancelable) ev.preventDefault();
    if (micState || devRafId) return;

    const waveBox = $("#liveWaveBox");
    if (waveBox) waveBox.classList.add("is-recording");
    resizeLiveWaveCanvas();
    $("#fusionBadge").textContent = "TEST DİNLEME";

    const loop = () => {
      devTick += 1;
      const t = devTick * 0.045;
      const amp = 0.25 + 0.5 * (0.5 + 0.5 * Math.sin(t * 1.9)) * (0.7 + 0.3 * Math.cos(t * 0.73));
      const baseFreq = 261.63 + 180 * (0.5 + 0.5 * Math.sin(t * 0.6));

      for (let i = 0; i < fakeBuf.length; i++) {
        const x = i / fakeBuf.length;
        fakeBuf[i] =
          (Math.sin(x * 26 + t * 5.2) * 0.68 +
            Math.sin(x * 58 - t * 3.1) * 0.22 +
            Math.sin(x * 92 + t * 7.4) * 0.1) *
          amp;
      }

      const rms = amp * 0.22;
      $("#levelBar").style.width = `${Math.min(100, Math.round(rms * 420))}%`;
      drawLiveConcentricWave(fakeBuf, rms, true);

      // Her 6 karede bir ibreyi ve nota bilgisini güncelle
      if (devTick % 6 === 0) {
        const midiExact = 69 + 12 * Math.log2(baseFreq / 440);
        const midi = Math.round(midiExact);
        const refHz = 440 * Math.pow(2, (midi - 69) / 12);
        const cents = 1200 * Math.log2(baseFreq / refHz);
        const noteTr = `${NOTE_NAMES_TR[((midi % 12) + 12) % 12]}${Math.floor(midi / 12) - 1}`;
        updateActiveFrequency({
          hz: baseFreq,
          note_tr: noteTr,
          midi,
          cents_offset: cents,
          is_prime: isPrimeInt(Math.floor(baseFreq)),
        });
      }

      devRafId = requestAnimationFrame(loop);
    };
    devRafId = requestAnimationFrame(loop);
  };

  btn.addEventListener("pointerdown", startDevWave);
  ["pointerup", "pointercancel", "pointerleave"].forEach((evt) => {
    btn.addEventListener(evt, stopDevWave);
  });
  window.addEventListener("blur", stopDevWave);
}

/* --- Başlangıç --- */

(async function init() {
  initAboutModal();
  initSourcesModal();
  initDevWaveHoldButton();
  initWaveBackground();
  resizeLiveWaveCanvas();
  startIdleLiveWave();
  updateActiveFrequency({
    hz: state.activeHz,
    note_tr: state.activeNote,
    midi: state.activeMidi,
    cents_offset: 0,
    is_prime: state.activePrime,
  });
  await Promise.all([loadFreqMatrix("midi100"), loadAntMatrix(), loadHealthInfo()]);
})();
