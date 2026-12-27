/**
 * Geçici Okul Ses Deneyi Modülü (Veri toplandıktan sonra güvenle silinebilir).
 *
 * Mevcut arayüze müdahale etmez: sağ alt köşede küçük bir "DENEY" butonu ekler.
 * Her telefon kendi rolünü seçer (Kayıt Yapan / Ses Çalan / Gözlemci).
 * Ölçüm sonuçları telefon tarayıcısında (localStorage) tutulur ve tek tıkla
 * CSV / WAV / TXT olarak indirilebilir.
 */
(() => {
  "use strict";

  const STORAGE_ROLE = "kf_exp_role_v1";
  const STORAGE_RECORDS = "kf_exp_records_v1";
  const STORAGE_NOTES = "kf_exp_notes_v1";
  const STORAGE_TRIALS = "kf_exp_trials_v1";
  const STORAGE_CHECKS = "kf_exp_checks_v1";

  const TEST_NOTES = [
    { id: "C3", label: "Do3 (C3)", hz: 130.8128 },
    { id: "A3", label: "La3 (A3)", hz: 220.0 },
    { id: "C4", label: "Do4 (C4)", hz: 261.6256 },
    { id: "E4", label: "Mi4 (E4)", hz: 329.6276 },
    { id: "G4", label: "Sol4 (G4)", hz: 391.9954 },
    { id: "A4", label: "La4 (A4)", hz: 440.0 },
    { id: "C5", label: "Do5 (C5)", hz: 523.2511 },
    { id: "G5", label: "Sol5 (G5)", hz: 783.9909 },
  ];

  const CHECKLIST_GROUPS = [
    {
      title: "1. Hazırlık (Başlamadan Önce)",
      items: [
        "Roller dağıtıldı: Kayıt Yapan, Ses Çalan ve Gözlemci telefonları hazır.",
        "Ses Çalan telefonun sesi %70–80 seviyesine getirildi, bildirimler sessize alındı.",
        "İki telefon arası 30 cm, 1 m ve 2 m mesafeler kabaca işaretlendi.",
      ],
    },
    {
      title: "2. Sessiz Ortam Kayıtları (Boş Sınıf / Kütüphane — 30 cm)",
      items: [
        "Do4 (C4) — en az 3 tekrar kayıt alındı.",
        "Mi4 (E4) — en az 3 tekrar kayıt alındı.",
        "La4 (A4) — en az 3 tekrar kayıt alındı.",
        "Pes / Tiz kontrol: La3 (A3) veya Do5 (C5) — 3 tekrar kayıt alındı.",
      ],
    },
    {
      title: "3. Gürültülü Ortam Kayıtları (Koridor / Kalabalık Sınıf — 30 cm)",
      items: [
        "Do4 (C4) — gürültülü ortamda 3 tekrar kayıt alındı.",
        "Mi4 (E4) — gürültülü ortamda 3 tekrar kayıt alındı.",
        "La4 (A4) — gürültülü ortamda 3 tekrar kayıt alındı.",
        "Ortamda ne tür gürültü olduğu (konuşma, zil, yankı vb.) nota yazıldı.",
      ],
    },
    {
      title: "4. Uzak Mesafe Kayıtları (1 m ve 2 m)",
      items: [
        "1 metre mesafeden A4 (veya C4) — 3 tekrar kayıt alındı.",
        "2 metre mesafeden A4 (veya C4) — 3 tekrar kayıt alındı.",
      ],
    },
    {
      title: "5. Farklı Ses Kaynağı & Kontrol (İsteğe Bağlı / Bonus)",
      items: [
        "Farklı bir ses kaynağı denendi (ör. ıslık, insan sesi veya müzik aleti / diyapazon).",
        "Aynı ses kaynağının daha kısık (%40) sesle testi yapıldı (1–2 kayıt).",
      ],
    },
    {
      title: "6. Veri Güvenliği & Kapanış",
      items: [
        "Kayıt Yapan telefondan CSV dosyası indirildi (en az 25–30 ölçüm).",
        "Örnek 1–2 adet ham WAV kaydı indirildi.",
        "Gözlemci notları (.txt) indirildi.",
        "Danışman öğretmene 5 dk bilgi verildi (yeni deneysel çerçeve & başlık durumu).",
      ],
    },
  ];

  const CHECKLIST_FLAT = CHECKLIST_GROUPS.flatMap((g) => g.items);

  const ROLE_LABELS = {
    recorder: "KAYIT YAPAN TELEFON",
    player: "SES ÇALAN TELEFON",
    observer: "GÖZLEMCİ / NOT TUTAN",
  };

  let state = {
    role: localStorage.getItem(STORAGE_ROLE) || "recorder",
    records: loadJson(STORAGE_RECORDS, []),
    notes: loadJson(STORAGE_NOTES, []),
    trials: Number(localStorage.getItem(STORAGE_TRIALS) || "0"),
    checks: loadJson(STORAGE_CHECKS, {}),
    lastWavBlob: null,
    lastWavName: "deney_kayit.wav",
    isRecording: false,
    stopRecordFn: null,
    audioCtx: null,
    activeOscNodes: [],
    playTimer: null,
  };

  function loadJson(key, fallback) {
    try {
      const raw = localStorage.getItem(key);
      return raw ? JSON.parse(raw) : fallback;
    } catch {
      return fallback;
    }
  }

  function saveJson(key, value) {
    try {
      localStorage.setItem(key, JSON.stringify(value));
    } catch {
      // Depolama doluysa sessiz geç
    }
  }

  function centsError(measuredHz, targetHz) {
    if (!measuredHz || !targetHz || measuredHz <= 0 || targetHz <= 0) return null;
    return 1200 * Math.log2(measuredHz / targetHz);
  }

  function isOctaveError(errCents) {
    if (errCents === null || !Number.isFinite(errCents)) return false;
    const absErr = Math.abs(errCents);
    if (absErr < 1000) return false;
    const k = Math.round(absErr / 1200);
    return k >= 1 && Math.abs(absErr - k * 1200) <= 80;
  }

  function fmtNum(val, digits = 2) {
    return val === null || val === undefined || !Number.isFinite(Number(val))
      ? "—"
      : Number(val).toFixed(digits);
  }

  function encodeWavFloat32(samples, sampleRate) {
    const buffer = new ArrayBuffer(44 + samples.length * 2);
    const view = new DataView(buffer);
    const writeStr = (off, str) => {
      for (let i = 0; i < str.length; i++) view.setUint8(off + i, str.charCodeAt(i));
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

  function triggerDownload(blob, filename) {
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  function escapeHtml(text) {
    return String(text || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  // --- Ses Çalan Telefon (Tamamen çevrimdışı Web Audio API) ---

  function stopTone() {
    if (state.playTimer) {
      clearTimeout(state.playTimer);
      state.playTimer = null;
    }
    state.activeOscNodes.forEach((node) => {
      try {
        node.stop();
      } catch {
        // Zaten durmuş olabilir
      }
      try {
        node.disconnect();
      } catch {
        // ignore
      }
    });
    state.activeOscNodes = [];
    document.querySelectorAll(".exp-note-btn.playing").forEach((b) => b.classList.remove("playing"));
    const status = document.getElementById("expPlayerStatus");
    if (status) status.textContent = "Hazır. Çalmak için bir notaya dokunun.";
  }

  function playTone(note, btnEl) {
    stopTone();
    const durSelect = document.getElementById("expPlayDur");
    const durationVal = durSelect ? durSelect.value : "2.5";

    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    if (!AudioCtx) {
      document.getElementById("expPlayerStatus").textContent = "Bu tarayıcı ses üretmeyi desteklemiyor.";
      return;
    }
    if (!state.audioCtx) state.audioCtx = new AudioCtx();
    if (state.audioCtx.state === "suspended") state.audioCtx.resume();

    const ctx = state.audioCtx;
    const now = ctx.currentTime;
    const master = ctx.createGain();
    master.gain.setValueAtTime(0.001, now);
    master.gain.exponentialRampToValueAtTime(0.42, now + 0.03);
    master.connect(ctx.destination);

    // Gerçek enstrümana daha yakın olması için hafif harmonik yapı
    const harmonics = [
      { mult: 1, gain: 0.72 },
      { mult: 2, gain: 0.2 },
      { mult: 3, gain: 0.08 },
    ];
    harmonics.forEach(({ mult, gain }) => {
      const osc = ctx.createOscillator();
      const g = ctx.createGain();
      osc.type = "sine";
      osc.frequency.setValueAtTime(note.hz * mult, now);
      g.gain.setValueAtTime(gain, now);
      osc.connect(g);
      g.connect(master);
      osc.start(now);
      state.activeOscNodes.push(osc);
    });

    btnEl.classList.add("playing");
    const status = document.getElementById("expPlayerStatus");
    if (status) {
      status.textContent = `Çalınıyor: ${note.label} · ${note.hz.toFixed(2)} Hz`;
      status.className = "exp-status ok";
    }

    if (durationVal !== "loop") {
      const secs = Number(durationVal);
      master.gain.setValueAtTime(0.42, now + Math.max(0.1, secs - 0.05));
      master.gain.exponentialRampToValueAtTime(0.001, now + secs);
      state.playTimer = setTimeout(stopTone, secs * 1000 + 60);
    }
  }

  // --- Kayıt Yapan Telefon ---

  async function toggleRecord() {
    if (state.isRecording && state.stopRecordFn) {
      state.stopRecordFn();
      return;
    }

    const status = document.getElementById("expRecStatus");
    const btn = document.getElementById("expBtnRecord");
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      status.textContent = "Mikrofon açılamadı. HTTPS adresiyle (Render) açtığınızdan emin olun.";
      status.className = "exp-status error";
      return;
    }

    let stream;
    try {
      try {
        stream = await navigator.mediaDevices.getUserMedia({
          audio: {
            echoCancellation: false,
            noiseSuppression: false,
            autoGainControl: false,
          },
        });
      } catch {
        stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      }
    } catch (err) {
      status.textContent = `Mikrofon izni reddedildi: ${err.message}`;
      status.className = "exp-status error";
      return;
    }

    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    const ctx = new AudioCtx();
    if (ctx.state === "suspended") await ctx.resume();

    const source = ctx.createMediaStreamSource(stream);
    const processor = ctx.createScriptProcessor(4096, 1, 1);
    const silentGain = ctx.createGain();
    silentGain.gain.value = 0;

    const chunks = [];
    processor.onaudioprocess = (ev) => {
      chunks.push(new Float32Array(ev.inputBuffer.getChannelData(0)));
    };
    source.connect(processor);
    processor.connect(silentGain);
    silentGain.connect(ctx.destination);

    state.isRecording = true;
    btn.classList.add("recording");
    btn.textContent = "DURDUR & ANALİZ ET";
    status.textContent = "Kayıt alınıyor (2,5 sn)...";
    status.className = "exp-status";

    let finished = false;
    const autoTimer = setTimeout(() => {
      if (!finished) finish();
    }, 2500);

    async function finish() {
      if (finished) return;
      finished = true;
      clearTimeout(autoTimer);
      state.isRecording = false;
      state.stopRecordFn = null;
      btn.classList.remove("recording");
      btn.textContent = "KAYDET & ÖLÇ (2,5 sn)";

      try {
        processor.disconnect();
        source.disconnect();
        silentGain.disconnect();
        stream.getTracks().forEach((t) => t.stop());
      } catch {
        // ignore
      }
      const sr = ctx.sampleRate;
      try {
        await ctx.close();
      } catch {
        // ignore
      }

      const total = chunks.reduce((acc, c) => acc + c.length, 0);
      if (total < 1024) {
        status.textContent = "Kayıt çok kısa oldu, tekrar deneyin.";
        status.className = "exp-status error";
        return;
      }
      const merged = new Float32Array(total);
      let pos = 0;
      for (const c of chunks) {
        merged.set(c, pos);
        pos += c.length;
      }

      const wavBlob = encodeWavFloat32(merged, sr);
      const env = document.getElementById("expEnv").value;
      const dist = document.getElementById("expDist").value;
      const noteId = document.getElementById("expTargetNote").value;
      const noteObj = TEST_NOTES.find((n) => n.id === noteId) || TEST_NOTES[2];
      const tag = document.getElementById("expTag").value.trim();

      state.lastWavBlob = wavBlob;
      state.lastWavName = `${env}_${noteObj.id}_${dist}_${Date.now()}.wav`
        .toLowerCase()
        .replace(/[^a-z0-9._-]+/g, "_");

      status.textContent = "Analiz ediliyor (YIN + HPS-FFT)...";
      status.className = "exp-status";

      try {
        const fd = new FormData();
        fd.append("file", wavBlob, state.lastWavName);
        const res = await fetch("/api/audio/analyze", { method: "POST", body: fd });
        const data = await res.json();
        if (!res.ok) throw new Error(data.detail || "Sunucu hatası");
        const a = data.analysis;

        const yinErr = a.yin_hz ? centsError(a.yin_hz, noteObj.hz) : null;
        const hpsErr = a.hps_hz ? centsError(a.hps_hz, noteObj.hz) : null;
        const hybErr = a.detected && a.hz ? centsError(a.hz, noteObj.hz) : null;

        const rec = {
          id: Date.now(),
          time: new Date().toLocaleTimeString("tr-TR"),
          env,
          dist,
          targetNote: noteObj.id,
          targetHz: noteObj.hz,
          tag,
          detected: Boolean(a.detected),
          yinHz: a.yin_hz,
          yinErr,
          hpsHz: a.hps_hz,
          hpsErr,
          hybridHz: a.hz,
          hybridErr: hybErr,
          hybridCorrect: hybErr !== null && Math.abs(hybErr) <= 50,
          octaveErr: isOctaveError(hybErr) || isOctaveError(yinErr),
          rmsDb: a.rms_db,
          fusionStatus: a.fusion_status,
        };

        state.records.unshift(rec);
        saveJson(STORAGE_RECORDS, state.records);
        renderRecords();

        if (!a.detected) {
          status.textContent = "Ses algılanamadı (çok sessiz/gürültülü) ama satır kaydedildi.";
          status.className = "exp-status error";
        } else {
          const okTxt = rec.hybridCorrect ? "DOĞRU" : "SAPMA";
          status.textContent =
            `${noteObj.id}: Hibrit ${fmtNum(a.hz)} Hz (${fmtNum(hybErr, 1)} sent) · ${okTxt}`;
          status.className = `exp-status ${rec.hybridCorrect ? "ok" : "error"}`;
        }
      } catch (err) {
        status.textContent = `Analiz hatası: ${err.message}`;
        status.className = "exp-status error";
      }
    }

    state.stopRecordFn = finish;
  }

  function renderRecords() {
    const body = document.getElementById("expTableBody");
    const stats = document.getElementById("expStats");
    if (!body || !stats) return;

    const total = state.records.length;
    const hybOk = state.records.filter((r) => r.hybridCorrect).length;
    const yinOk = state.records.filter((r) => r.yinErr !== null && Math.abs(r.yinErr) <= 50).length;
    const hpsOk = state.records.filter((r) => r.hpsErr !== null && Math.abs(r.hpsErr) <= 50).length;

    const pct = (n) => (total ? `%${((100 * n) / total).toFixed(0)}` : "—");
    stats.innerHTML = `
      <div class="exp-stat"><span>Toplam Kayıt</span><strong>${total}</strong></div>
      <div class="exp-stat"><span>YIN / HPS Doğru</span><strong>${pct(yinOk)} / ${pct(hpsOk)}</strong></div>
      <div class="exp-stat"><span>Hibrit Doğru</span><strong>${pct(hybOk)}</strong></div>
    `;

    if (!total) {
      body.innerHTML = `<tr><td colspan="7" style="color:#8b94a4;text-align:center;padding:14px;">Henüz kayıt yok.</td></tr>`;
      return;
    }

    body.innerHTML = state.records
      .map(
        (r) => `
      <tr>
        <td>${escapeHtml(r.env)} / ${escapeHtml(r.dist)}</td>
        <td>${escapeHtml(r.targetNote)}</td>
        <td>${fmtNum(r.yinErr, 1)}</td>
        <td>${fmtNum(r.hpsErr, 1)}</td>
        <td class="${r.hybridCorrect ? "exp-ok" : "exp-bad"}">${fmtNum(r.hybridErr, 1)}</td>
        <td>${r.detected ? (r.hybridCorrect ? "✓" : "✗") : "Sessiz"}</td>
        <td><button class="exp-del-row" data-id="${r.id}" title="Sil">×</button></td>
      </tr>`
      )
      .join("");

    body.querySelectorAll(".exp-del-row").forEach((btn) => {
      btn.addEventListener("click", () => {
        const id = Number(btn.dataset.id);
        state.records = state.records.filter((r) => r.id !== id);
        saveJson(STORAGE_RECORDS, state.records);
        renderRecords();
      });
    });
  }

  function downloadCsv() {
    if (!state.records.length) {
      alert("İndirilecek kayıt yok.");
      return;
    }
    const headers = [
      "zaman",
      "ortam",
      "mesafe",
      "etiket",
      "hedef_nota",
      "hedef_hz",
      "algilandi",
      "yin_hz",
      "yin_hata_sent",
      "hps_hz",
      "hps_hata_sent",
      "hibrit_hz",
      "hibrit_hata_sent",
      "hibrit_dogru_50sent",
      "oktav_hatasi",
      "rms_db",
      "birlesme_durumu",
    ];
    const rows = state.records.map((r) =>
      [
        r.time,
        r.env,
        r.dist,
        r.tag,
        r.targetNote,
        fmtNum(r.targetHz, 4),
        r.detected ? 1 : 0,
        r.yinHz ?? "",
        r.yinErr !== null ? fmtNum(r.yinErr, 2) : "",
        r.hpsHz ?? "",
        r.hpsErr !== null ? fmtNum(r.hpsErr, 2) : "",
        r.hybridHz ?? "",
        r.hybridErr !== null ? fmtNum(r.hybridErr, 2) : "",
        r.hybridCorrect ? 1 : 0,
        r.octaveErr ? 1 : 0,
        r.rmsDb ?? "",
        r.fusionStatus ?? "",
      ]
        .map((v) => `"${String(v).replace(/"/g, '""')}"`)
        .join(",")
    );
    const csv = "\uFEFF" + headers.join(",") + "\n" + rows.join("\n");
    triggerDownload(
      new Blob([csv], { type: "text/csv;charset=utf-8;" }),
      `okul_ses_deneyi_${new Date().toISOString().slice(0, 10)}.csv`
    );
  }

  // --- Gözlemci Rolü ---

  function renderObserver() {
    const countEl = document.getElementById("expTrialCount");
    if (countEl) countEl.textContent = String(state.trials);

    const progEl = document.getElementById("expCheckProgress");
    if (progEl) {
      const done = CHECKLIST_FLAT.filter((_, i) => Boolean(state.checks[i])).length;
      const total = CHECKLIST_FLAT.length;
      progEl.textContent = `İlerleme: ${done} / ${total} tamamlandı`;
    }

    const listEl = document.getElementById("expNotesList");
    if (!listEl) return;
    if (!state.notes.length) {
      listEl.innerHTML = `<div style="color:#8b94a4;font-size:12px;">Henüz saha notu eklenmedi.</div>`;
      return;
    }
    listEl.innerHTML = state.notes
      .map(
        (n) =>
          `<div style="padding:7px 9px;background:#121419;border:1px solid #262c36;border-radius:7px;font-size:12px;margin-bottom:6px;">
            <strong style="color:#ff9c78;">${escapeHtml(n.time)}</strong> · ${escapeHtml(n.text)}
          </div>`
      )
      .join("");
  }

  // --- Rol Değişimi & Modal Kurulumu ---

  function setRole(role) {
    if (!ROLE_LABELS[role]) role = "recorder";
    if (role !== "player") stopTone();
    state.role = role;
    localStorage.setItem(STORAGE_ROLE, role);

    document.querySelectorAll(".exp-role-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.role === role);
    });
    document.querySelectorAll(".exp-pane").forEach((p) => {
      p.classList.toggle("active", p.dataset.pane === role);
    });
    const badge = document.getElementById("expRoleBadge");
    if (badge) badge.textContent = `AKTİF ROL: ${ROLE_LABELS[role]}`;
  }

  function buildUi() {
    const fab = document.createElement("button");
    fab.type = "button";
    fab.className = "exp-fab";
    fab.id = "expFabBtn";
    fab.innerHTML = `<span class="exp-fab-dot" aria-hidden="true"></span><span>DENEY</span>`;

    const backdrop = document.createElement("div");
    backdrop.className = "exp-backdrop";
    backdrop.id = "expBackdrop";
    backdrop.hidden = true;
    backdrop.setAttribute("role", "dialog");
    backdrop.setAttribute("aria-modal", "true");
    backdrop.setAttribute("aria-label", "Okul Ses Deneyi Paneli");

    const noteOptions = TEST_NOTES.map(
      (n) => `<option value="${n.id}" ${n.id === "A4" ? "selected" : ""}>${n.label} — ${n.hz.toFixed(1)} Hz</option>`
    ).join("");

    const noteButtons = TEST_NOTES.map(
      (n) =>
        `<button type="button" class="exp-note-btn" data-note="${n.id}">
          <strong>${n.id}</strong><span>${n.hz.toFixed(1)} Hz</span>
        </button>`
    ).join("");

    let flatIdx = 0;
    const checksHtml = CHECKLIST_GROUPS.map((group) => {
      const itemsHtml = group.items
        .map((label) => {
          const i = flatIdx++;
          return `
          <li>
            <label>
              <input type="checkbox" class="exp-check-input" data-idx="${i}" ${state.checks[i] ? "checked" : ""} />
              <span>${escapeHtml(label)}</span>
            </label>
          </li>`;
        })
        .join("");
      return `<div class="exp-check-group"><h4>${escapeHtml(group.title)}</h4><ul class="exp-checklist">${itemsHtml}</ul></div>`;
    }).join("");

    backdrop.innerHTML = `
      <div class="exp-modal">
        <div class="exp-head">
          <div>
            <span class="exp-eyebrow">GEÇİCİ SAHA ARACI</span>
            <h2 class="exp-title">OKUL SES DENEYİ</h2>
          </div>
          <button type="button" class="exp-close" id="expCloseBtn">KAPAT</button>
        </div>

        <p class="exp-role-label">Bu telefon deneyde hangi işi yapıyor?</p>
        <div class="exp-roles">
          <button type="button" class="exp-role-btn" data-role="recorder">
            <strong>Kayıt Yapan</strong>
            <span>Mikrofonla ölçüm alır &amp; CSV kaydeder</span>
          </button>
          <button type="button" class="exp-role-btn" data-role="player">
            <strong>Ses Çalan</strong>
            <span>Referans notayı hoparlörden çalar</span>
          </button>
          <button type="button" class="exp-role-btn" data-role="observer">
            <strong>Gözlemci</strong>
            <span>Sayaç, kontrol listesi &amp; not tutar</span>
          </button>
        </div>

        <div class="exp-role-badge" id="expRoleBadge"></div>

        <!-- KAYIT YAPAN -->
        <div class="exp-pane" data-pane="recorder">
          <p class="exp-tip">
            Ölçümler bu telefonun tarayıcısında saklanır. İş bitince mutlaka <strong>CSV İndir</strong> butonuna basın.
          </p>
          <div class="exp-grid">
            <div class="exp-field">
              <label for="expEnv">ORTAM</label>
              <select id="expEnv">
                <option value="Sessiz">Sessiz Sınıf / Kütüphane</option>
                <option value="Gurultulu">Hafif Gürültülü (Koridor/Sınıf)</option>
                <option value="Uzak">Uzak Mesafe</option>
              </select>
            </div>
            <div class="exp-field">
              <label for="expDist">MESAFE</label>
              <select id="expDist">
                <option value="30cm">30 cm</option>
                <option value="1m">1 metre</option>
                <option value="2m">2 metre</option>
              </select>
            </div>
            <div class="exp-field">
              <label for="expTargetNote">HEDEF NOTA</label>
              <select id="expTargetNote">${noteOptions}</select>
            </div>
            <div class="exp-field">
              <label for="expTag">KISA NOT (isteğe bağlı)</label>
              <input id="expTag" type="text" placeholder="Örn: Tekrar 1" maxlength="40" />
            </div>
          </div>

          <div class="exp-actions">
            <button type="button" class="exp-btn exp-btn-primary" id="expBtnRecord">KAYDET &amp; ÖLÇ (2,5 sn)</button>
            <button type="button" class="exp-btn" id="expBtnCsv">CSV İNDİR</button>
            <button type="button" class="exp-btn" id="expBtnWav">SON WAV</button>
            <button type="button" class="exp-btn exp-btn-danger" id="expBtnClear">TEMİZLE</button>
          </div>
          <div class="exp-status" id="expRecStatus">Hazır. Diğer telefondan nota çalarken kayda basın.</div>
          <div class="exp-stats" id="expStats"></div>
          <div class="exp-table-wrap">
            <table class="exp-table">
              <thead>
                <tr>
                  <th>Ortam / Mesafe</th>
                  <th>Nota</th>
                  <th>YIN (¢)</th>
                  <th>HPS (¢)</th>
                  <th>Hibrit (¢)</th>
                  <th>Sonuç</th>
                  <th></th>
                </tr>
              </thead>
              <tbody id="expTableBody"></tbody>
            </table>
          </div>
        </div>

        <!-- SES ÇALAN -->
        <div class="exp-pane" data-pane="player">
          <p class="exp-tip">
            Bu telefon sadece <strong>temiz referans ses kaynağı</strong>dır (internet gerekmez). Telefon sesini %70–80 seviyesine getirin.
          </p>
          <div class="exp-field" style="max-width:220px;">
            <label for="expPlayDur">ÇALMA SÜRESİ</label>
            <select id="expPlayDur">
              <option value="2.5">2,5 saniye</option>
              <option value="4">4 saniye</option>
              <option value="loop">Sürekli (durdurana kadar)</option>
            </select>
          </div>
          <div class="exp-note-grid">${noteButtons}</div>
          <div class="exp-actions">
            <button type="button" class="exp-btn exp-btn-danger" id="expBtnStopTone">SESİ DURDUR</button>
          </div>
          <div class="exp-status" id="expPlayerStatus">Hazır. Çalmak için bir notaya dokunun.</div>
        </div>

        <!-- GÖZLEMCİ -->
        <div class="exp-pane" data-pane="observer">
          <div class="exp-status ok" id="expCheckProgress" style="margin-top:0;"></div>
          <div class="exp-check-groups">${checksHtml}</div>
          <div class="exp-counter">
            <button type="button" class="exp-btn" id="expTrialMinus">−</button>
            <strong id="expTrialCount">0</strong>
            <button type="button" class="exp-btn exp-btn-primary" id="expTrialPlus">+1 DENEME</button>
            <button type="button" class="exp-btn" id="expTrialReset">Sıfırla</button>
          </div>
          <textarea class="exp-textarea" id="expNoteInput" placeholder="Saha notu yazın (ör. koridordan zil çaldı, cam açıktı)..."></textarea>
          <div class="exp-actions">
            <button type="button" class="exp-btn exp-btn-primary" id="expBtnAddNote">NOTU EKLE</button>
            <button type="button" class="exp-btn" id="expBtnExportNotes">NOTLARI İNDİR (.txt)</button>
          </div>
          <div id="expNotesList"></div>
        </div>
      </div>
    `;

    document.body.appendChild(fab);
    document.body.appendChild(backdrop);

    const open = () => {
      backdrop.hidden = false;
      renderRecords();
      renderObserver();
    };
    const close = () => {
      stopTone();
      backdrop.hidden = true;
    };

    fab.addEventListener("click", open);
    backdrop.querySelector("#expCloseBtn").addEventListener("click", close);
    backdrop.addEventListener("click", (e) => {
      if (e.target === backdrop) close();
    });

    backdrop.querySelectorAll(".exp-role-btn").forEach((b) => {
      b.addEventListener("click", () => setRole(b.dataset.role));
    });

    backdrop.querySelector("#expBtnRecord").addEventListener("click", toggleRecord);
    backdrop.querySelector("#expBtnCsv").addEventListener("click", downloadCsv);
    backdrop.querySelector("#expBtnWav").addEventListener("click", () => {
      if (!state.lastWavBlob) {
        alert("Henüz bu oturumda alınmış bir WAV kaydı yok.");
        return;
      }
      triggerDownload(state.lastWavBlob, state.lastWavName);
    });
    backdrop.querySelector("#expBtnClear").addEventListener("click", () => {
      if (!state.records.length) return;
      if (!confirm("Bu telefondaki tüm deney kayıtları silinsin mi?")) return;
      state.records = [];
      saveJson(STORAGE_RECORDS, state.records);
      renderRecords();
    });

    backdrop.querySelectorAll(".exp-note-btn").forEach((b) => {
      b.addEventListener("click", () => {
        const note = TEST_NOTES.find((n) => n.id === b.dataset.note);
        if (note) playTone(note, b);
      });
    });
    backdrop.querySelector("#expBtnStopTone").addEventListener("click", stopTone);

    backdrop.querySelectorAll(".exp-check-input").forEach((inp) => {
      inp.addEventListener("change", () => {
        state.checks[inp.dataset.idx] = inp.checked;
        saveJson(STORAGE_CHECKS, state.checks);
        renderObserver();
      });
    });
    backdrop.querySelector("#expTrialPlus").addEventListener("click", () => {
      state.trials += 1;
      localStorage.setItem(STORAGE_TRIALS, String(state.trials));
      renderObserver();
    });
    backdrop.querySelector("#expTrialMinus").addEventListener("click", () => {
      state.trials = Math.max(0, state.trials - 1);
      localStorage.setItem(STORAGE_TRIALS, String(state.trials));
      renderObserver();
    });
    backdrop.querySelector("#expTrialReset").addEventListener("click", () => {
      state.trials = 0;
      localStorage.setItem(STORAGE_TRIALS, "0");
      renderObserver();
    });
    backdrop.querySelector("#expBtnAddNote").addEventListener("click", () => {
      const inp = backdrop.querySelector("#expNoteInput");
      const text = inp.value.trim();
      if (!text) return;
      state.notes.unshift({ time: new Date().toLocaleTimeString("tr-TR"), text });
      saveJson(STORAGE_NOTES, state.notes);
      inp.value = "";
      renderObserver();
    });
    backdrop.querySelector("#expBtnExportNotes").addEventListener("click", () => {
      let exportIdx = 0;
      const lines = [
        `Deneme Sayısı: ${state.trials}`,
        "",
        ...CHECKLIST_GROUPS.flatMap((g) => [
          g.title,
          ...g.items.map((c) => {
            const checked = state.checks[exportIdx++] ? "x" : " ";
            return `  [${checked}] ${c}`;
          }),
          "",
        ]),
        "Saha Notları:",
        ...state.notes.map((n) => `- ${n.time}: ${n.text}`),
      ];
      triggerDownload(
        new Blob([lines.join("\n")], { type: "text/plain;charset=utf-8;" }),
        `okul_gozlem_notlari_${new Date().toISOString().slice(0, 10)}.txt`
      );
    });

    setRole(state.role);
    renderRecords();
    renderObserver();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", buildUi);
  } else {
    buildUi();
  }
})();
