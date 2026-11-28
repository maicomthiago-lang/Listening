
const $ = s => document.querySelector(s);
const state = { mode:"ondemand", listening:false };
const API_BASE = window.Capacitor?.isNativePlatform?.()
  ? "https://listening-wheat.vercel.app" : "";
const mobileClient = Boolean(
  navigator.userAgentData?.mobile || /Android|iPhone|iPad|iPod/i.test(navigator.userAgent) ||
  (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1) ||
  ["ios", "android"].includes(window.Capacitor?.getPlatform?.())
);

function toast(msg){
  const t = $("#toast"); t.textContent = msg; t.classList.add("show");
  clearTimeout(t._h); t._h = setTimeout(()=>t.classList.remove("show"), 2600);
}
async function api(path, opts={}){
  const r = await fetch(new URL(path, API_BASE || location.origin), {headers:{"Content-Type":"application/json"}, ...opts});
  if(!r.ok) throw new Error(await r.text());
  return r.headers.get("content-type")?.includes("json") ? r.json() : r.text();
}
function esc(s){ return (s||"").replace(/[<>&"]/g, c=>({"<":"&lt;",">":"&gt;","&":"&amp;",'"':"&quot;"}[c])); }

let cfg = {};
let capabilities = {downloads:true, folder_picker:true, local_audio_capture:true};
async function loadSettings(){
  [cfg, capabilities] = await Promise.all([api("/api/settings"), api("/api/capabilities")]);
  $("#folderName").value = cfg.folder_name ?? "Listen";
  $("#organization").value = cfg.organization ?? "single";
  $("#format").value = cfg.format ?? "video";
  $("#quality").value = String(cfg.quality ?? 2160);
  $("#autoSave").checked = !!cfg.auto_save;
  $("#autoYoutube").checked = !!cfg.auto_youtube;
  $("#playlistName").value = cfg.playlist_name ?? "Listen — Offline";
  $("#autoPlaylist").checked = !!cfg.auto_playlist;
  $("#basePath").textContent = cfg.base_dir || "Escolha uma pasta base para criação automática";
  $("#basePath").classList.toggle("set", !!cfg.base_dir);
  if (mobileClient) {
    document.querySelector('.mode[data-mode="continuous"]').hidden = true;
    $("#listenLabel").textContent = "Usar microfone";
    $("#pickBase").hidden = true;
    $("#basePath").hidden = true;
    if (cfg.mode === "continuous") api("/api/mode/ondemand", {method:"POST"}).catch(()=>{});
  }
  if (!capabilities.folder_picker) { $("#pickBase").hidden = true; $("#basePath").hidden = true; }
  if (!capabilities.downloads) $("#autoSave").closest("label").hidden = true;
  setMode(mobileClient ? "ondemand" : (cfg.mode ?? "ondemand"), false);
}
function collect(){
  return {
    folder_name: $("#folderName").value.trim() || "Listen",
    organization: $("#organization").value,
    format: $("#format").value,
    quality: Number($("#quality").value),
    auto_save: $("#autoSave").checked,
    auto_youtube: $("#autoYoutube").checked,
    playlist_name: $("#playlistName").value.trim(),
    auto_playlist: $("#autoPlaylist").checked
  };
}
let saveTimer;
function save(){
  clearTimeout(saveTimer);
  saveTimer = setTimeout(()=>api("/api/settings",{method:"POST",body:JSON.stringify(collect())}).catch(()=>{}), 250);
}
document.querySelectorAll("input,select").forEach(el=>el.addEventListener("input", save));
document.querySelectorAll("input[type=checkbox],select").forEach(el=>el.addEventListener("change", save));

$("#pickBase").onclick = $("#basePath").onclick = async () => {
  const r = await api("/api/pick-folder", {method:"POST"});
  if(r.path){ cfg.base_dir = r.path; $("#basePath").textContent = r.path;
    $("#basePath").classList.add("set"); toast("Pasta base definida"); }
};
$("#connectYt").onclick = async () => {
  const r = await api("/api/youtube/connect", {method:"POST"});
  if(r.url) window.open(r.url, "_blank");
  toast(r.message || "Abra a URL para autorizar");
};

function setMode(mode, push=true){
  state.mode = mode;
  document.querySelectorAll(".mode").forEach(b=>b.classList.toggle("on", b.dataset.mode===mode));
  if(push) api(`/api/mode/${mode}`, {method:"POST"}).catch(()=>{});
}
document.querySelectorAll(".mode").forEach(b=>b.onclick = ()=>setMode(b.dataset.mode));

function setListening(on){
  state.listening = on;
  const btn = $("#listen");
  btn.classList.toggle("listening", on);
  $("#listenLabel").textContent = on ? "Ouvindo..." : (mobileClient ? "Usar microfone" : "Ouvir agora");
  if(on){
    $("#slot").className = "slot pulse";
    $("#slot").innerHTML = `<div class="note">◉</div><strong>Capturando áudio...</strong><small>Aguarde a identificação</small>`;
  }
}
async function convertToRecognitionWav(blob){
  const AudioCtx = window.AudioContext || window.webkitAudioContext;
  const OfflineCtx = window.OfflineAudioContext || window.webkitOfflineAudioContext;
  if(!AudioCtx || !OfflineCtx) throw new Error("Este navegador n?o consegue converter o ?udio gravado.");
  const context = new AudioCtx();
  let decoded;
  try{
    decoded = await context.decodeAudioData(await blob.arrayBuffer());
  }finally{
    await context.close();
  }
  const sampleRate = 16000;
  const frameCount = Math.max(1, Math.ceil(Math.min(decoded.duration, 20) * sampleRate));
  const offline = new OfflineCtx(1, frameCount, sampleRate);
  const source = offline.createBufferSource();
  source.buffer = decoded;
  source.connect(offline.destination);
  const mono = await offline.startRendering();
  const samples = mono.getChannelData(0);
  const wav = new ArrayBuffer(44 + samples.length * 2);
  const view = new DataView(wav);
  const writeText = (offset, value) => [...value].forEach((char, i) => view.setUint8(offset + i, char.charCodeAt(0)));
  writeText(0, "RIFF"); view.setUint32(4, 36 + samples.length * 2, true);
  writeText(8, "WAVE"); writeText(12, "fmt "); view.setUint32(16, 16, true);
  view.setUint16(20, 1, true); view.setUint16(22, 1, true);
  view.setUint32(24, sampleRate, true); view.setUint32(28, sampleRate * 2, true);
  view.setUint16(32, 2, true); view.setUint16(34, 16, true);
  writeText(36, "data"); view.setUint32(40, samples.length * 2, true);
  for(let i = 0; i < samples.length; i++){
    const value = Math.max(-1, Math.min(1, samples[i]));
    view.setInt16(44 + i * 2, value < 0 ? value * 0x8000 : value * 0x7fff, true);
  }
  return new Blob([wav], {type:"audio/wav"});
}
async function listenFromMobileMicrophone(){
  if(!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder){
    throw new Error("Este navegador não oferece gravação pelo microfone.");
  }
  const stream = await navigator.mediaDevices.getUserMedia({audio:true});
  try{
    const mimeType = ["audio/mp4", "audio/webm;codecs=opus", "audio/webm", "audio/ogg"]
      .find(type => MediaRecorder.isTypeSupported(type));
    const recorder = new MediaRecorder(stream, mimeType ? {mimeType} : undefined);
    const chunks = [];
    const blob = await new Promise((resolve, reject) => {
      recorder.ondataavailable = e => { if(e.data.size) chunks.push(e.data); };
      recorder.onerror = e => reject(e.error || new Error("Falha ao gravar o microfone."));
      recorder.onstop = () => resolve(new Blob(chunks, {type:recorder.mimeType || mimeType || "audio/mp4"}));
      recorder.start();
      setTimeout(() => { if(recorder.state === "recording") recorder.stop(); },
        Math.max(3, Number(cfg.segment_seconds) || 10) * 1000);
    });
    if(!blob.size) throw new Error("O microfone não capturou áudio.");
    const wav = await convertToRecognitionWav(blob);
    const form = new FormData();
    form.append("file", wav, "microphone.wav");
    const response = await fetch(new URL("/api/upload", API_BASE || location.origin), {method:"POST", body:form});
    if(!response.ok) throw new Error(await response.text());
    return response.json();
  }finally{
    stream.getTracks().forEach(track => track.stop());
  }
}
async function listen(){
  if(state.listening) return;
  setListening(true);
  try{
    const r = mobileClient
      ? await listenFromMobileMicrophone()
      : await api("/api/listen", {method:"POST"});
    if(!r.id) renderEmpty("Nada identificado", "Tente novamente mais perto da fonte ou com mais volume");
    else renderResult(r);
  }catch(e){ renderEmpty(mobileClient ? "Falha no microfone" : "Falha na captura",
    e.message || (mobileClient ? "Permita o acesso ao microfone" : "Verifique o dispositivo de áudio")); }
  finally{ setListening(false); }
}
$("#listen").onclick = listen;

$("#uploadBtn").onclick = ()=>$("#file").click();
$("#file").onchange = async e => {
  const f = e.target.files[0]; if(!f) return;
  setListening(true);
  try{
    const fd = new FormData();
    fd.append("file", mobileClient ? await convertToRecognitionWav(f) : f,
      mobileClient ? "upload.wav" : f.name);
    const response = await fetch(new URL("/api/upload", API_BASE || location.origin), {method:"POST", body:fd});
    if(!response.ok) throw new Error(await response.text());
    const r = await response.json();
    if(!r.id) renderEmpty("Nada identificado no arquivo", "O trecho pode ser curto ou conter só ruído");
    else renderResult(r);
  }catch{ renderEmpty("Falha ao enviar", "Tente outro arquivo"); }
  finally{ setListening(false); e.target.value=""; }
};

function renderEmpty(title, sub){
  $("#slot").className = "slot";
  $("#slot").innerHTML = `<div class="note">♪</div><strong>${esc(title)}</strong><small>${esc(sub)}</small>`;
}
async function renderResult(r){
  try {
    const remoteId = r.id;
    const saved = await window.ouvetagHistory.save(r);
    Object.assign(r, saved, {remote_id: remoteId});
  } catch (e) {
    toast("Não foi possível salvar o histórico local: " + e.message);
  }
  $("#slot").className = "slot";
  $("#slot").innerHTML = `
    <div class="result">
      ${r.cover ? `<img src="${esc(r.cover)}" alt="">` : ""}
      <div class="meta">
        <div class="t">${esc(r.title)}</div>
        <div class="a">${esc(r.artist)}${r.album ? " · " + esc(r.album) : ""}</div>
        <div class="badges">
          <span class="tag conf">${Math.round((r.confidence||0)*100)}% confiança</span>
          <span class="tag">${esc(r.source||"shazam")}</span>
          ${r.year ? `<span class="tag">${esc(r.year)}</span>` : ""}
        </div>
        <div class="row">
          ${capabilities.downloads ? `<button class="dlb" data-dl="${r.id}">↓ Baixar ${r.format === "audio" ? "áudio" : r.quality + "p"}</button>` : ""}
          <button class="ytb" data-yt="${r.id}">+ YT</button>
        </div>
      </div>
    </div>`;
  bindRowActions($("#slot"));
  if(!r.auto) toast("Confirme o download");
}
function bindRowActions(scope){
  scope.querySelectorAll("[data-dl]").forEach(b=>b.onclick = ()=>download(b.dataset.dl, b));
  scope.querySelectorAll("[data-yt]").forEach(b=>b.onclick = ()=>openYt(b.dataset.yt));
}

function rowHtml(h){
  const time = h.created_at ? new Date(h.created_at).toLocaleTimeString([], {hour:"2-digit",minute:"2-digit"}) : h.time || "";
  return `<li id="h${h.id}">
    <div class="info">
      <div class="ht">${esc(h.title)}</div>
      <div class="ha">${esc(h.artist)}</div>
    </div>
    <span class="time">${esc(time)}</span>
    <button class="ytb" data-yt="${h.id}">+ YT</button>
    ${capabilities.downloads ? `<button class="dlb ${h.folder ? "done" : ""}" data-dl="${h.id}">${h.folder ? "✓ Salvo" : "↓ Download"}</button>` : ""}
  </li>`;
}
async function loadHistory(){
  const list = await window.ouvetagHistory.list();
  $("#history").innerHTML = list.length ? list.map(rowHtml).join("") : `<div class="empty">Nenhuma identificação salva ainda.</div>`;
  bindRowActions($("#history"));
}
async function download(id, btn){
  btn.disabled = true; btn.textContent = "Baixando...";
  try{
    const row = await window.ouvetagHistory.get(id);
    if(!row?.remote_id) throw new Error("Registro sem referência no servidor");
    await api(`/api/history/${row.remote_id}/download`, {method:"POST"});
    toast("Download iniciado");
  }catch{ toast("Falha ao iniciar"); btn.disabled=false; btn.textContent="↓ Download"; }
}
async function openYt(id){
  const row = await window.ouvetagHistory.get(id);
  if(!row) return;
  const r = row.remote_id
    ? await api(`/api/history/${row.remote_id}/youtube`, {method:"POST"})
    : {url:`https://www.youtube.com/results?search_query=${encodeURIComponent(row.artist + " " + row.title)}`,message:"Busca aberta"};
  await window.ouvetagHistory.update(id, {yt_url:r.url});
  if(r.url) window.open(r.url, "_blank");
  toast(r.message || "Busca aberta no YouTube");
}
$("#clear").onclick = async ()=>{ await window.ouvetagHistory.clear(); await loadHistory(); toast("Lista limpa"); };
$("#export").onclick = async ()=>{
  const rows = await window.ouvetagHistory.list();
  const csv = ["titulo,artista,album,ano,confianca,fonte", ...rows.map(r =>
    [r.title,r.artist,r.album,r.year,r.confidence,r.source].map(v => `"${String(v||"").replaceAll('"','""')}"`).join(","))].join("\n");
  const url = URL.createObjectURL(new Blob(["\ufeff",csv], {type:"text/csv;charset=utf-8"}));
  const a = Object.assign(document.createElement("a"), {href:url, download:"ouvetag.csv"});
  a.click(); URL.revokeObjectURL(url);
};

const serviceOrigin = API_BASE || location.origin;
const ws = new WebSocket(`${serviceOrigin.replace(/^http/, "ws")}/ws`);
ws.onmessage = e => {
  const m = JSON.parse(e.data);
  if(m.event === "candidate"){
    if(m.trigger === "continuous"){ renderResult(m); loadHistory(); }
  }
  if(m.event === "downloaded"){ loadHistory(); toast("Salvo em " + m.folder); }
  if(m.event === "error"){ toast(m.message); }
};

document.addEventListener("keydown", e => {
  if(e.code === "Space" && !/input|select|textarea/i.test(document.activeElement.tagName)){
    e.preventDefault(); listen();
  }
});

window.ouvetagStorageReady.then(() => { loadSettings(); loadHistory(); }).catch(e => {
  toast("Falha ao abrir o armazenamento local: " + e.message);
});
if ("serviceWorker" in navigator && !window.Capacitor?.isNativePlatform?.()) {
  window.addEventListener("load", () => navigator.serviceWorker.register("/sw.js").catch(() => {}));
}
