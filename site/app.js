// SPDX-License-Identifier: MIT
"use strict";
const $ = id => document.getElementById(id);
const crcTable = new Uint32Array(256);
for (let i = 0; i < 256; ++i) {
  let x = i;
  for (let k = 0; k < 8; ++k) x = (x >>> 1) ^ ((x & 1) ? 0xedb88320 : 0);
  crcTable[i] = x >>> 0;
}
function crc32(bytes, start, count) {
  let v = 0xffffffff;
  for (let i = start; i < start + count; ++i) v = (v >>> 8) ^ crcTable[(v ^ bytes[i]) & 255];
  return (~v) >>> 0;
}

function parseRvr(bytes) {
  const dv = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  const u32 = p => dv.getUint32(p, true);
  const real = p => dv.getFloat64(p, true);
  const wide = p => dv.getBigUint64(p, true);
  const magic = p => String.fromCharCode(...bytes.subarray(p,p+4));
  if (bytes.length < 64 || bytes.length > 4800016 || magic(0) !== "RVR1" ||
      u32(4) !== 48 || u32(12) !== crc32(bytes,0,12)) throw Error("header");
  const count = u32(8);
  if (count < 1 || count > 100000 || bytes.length !== 16 + count*48) throw Error("size");
  let previous = 0n, min = Infinity, max = -Infinity;
  const samples = [];
  for (let i = 0; i < count; ++i) {
    const p = 16 + i*48;
    const t = wide(p+20), c = real(p+28), variance = real(p+36);
    if (magic(p) !== "ROVE" || bytes[p+4] !== 1 || bytes[p+5] ||
        bytes[p+6] !== 1 || bytes[p+7] || u32(p+8) !== 48 ||
        u32(p+44) !== crc32(bytes,p,44) || wide(p+12) !== BigInt(i+1) ||
        t < previous || t > 0x7fffffffffffffffn ||
        !Number.isFinite(c) || c < -273.15 || c > 10000 ||
        !Number.isFinite(variance) || variance < 0 || variance > 1e12) throw Error("sample");
    samples.push({t, c, variance});
    previous = t;
    min = Math.min(c,min);
    max = Math.max(c,max);
  }
  return {samples, min, max, bytes:bytes.length};
}

let language = "zh";
let source, selected = 0, isExample = true, timer, generation = 0;
let xAt, yAt;
const tr = (zh,en) => language === "en" ? en : zh;
const svgElement = (kind, attrs, text) => {
  const element = document.createElementNS("http://www.w3.org/2000/svg",kind);
  Object.entries(attrs).forEach(([k,v]) => element.setAttribute(k,String(v)));
  if (text !== undefined) element.textContent = text;
  return element;
};
function clock(ns) {
  const sec = Number(ns / 1000000000n);
  if (ns > 0n && ns < 1000000000n) return (Number(ns)/1e6).toFixed(1)+" ms";
  if (sec > 359999) return (sec/86400).toFixed(2)+" d";
  return String(Math.floor(sec/60)).padStart(2,"0")+":"+String(sec%60).padStart(2,"0");
}

function curveIndices(data) {
  const n = data.length;
  if (n <= 1600) return Array.from({length:n}, (_,i) => i);
  const indices = [0];
  const step = Math.ceil(n / 800);
  for (let start = 1; start < n - 1; start += step) {
    let low = start, high = start;
    for (let i = start; i < Math.min(n-1,start+step); ++i) {
      if (data[i].c < data[low].c) low = i;
      if (data[i].c > data[high].c) high = i;
    }
    indices.push(Math.min(low,high));
    if (low !== high) indices.push(Math.max(low,high));
  }
  indices.push(n-1);
  return indices;
}

function draw() {
  const {samples, min, max} = source;
  const last = samples.length-1, firstTime = samples[0].t, span = samples[last].t - firstTime;
  const lo = Math.floor(min-.1), hi = Math.max(lo+1, Math.ceil(max+.1));
  const small = window.innerWidth <= 560;
  const width = small ? 480 : 800;
  const left = 49, right = width-25;
  $("chart").setAttribute("viewBox", "0 0 "+width+" 264");
  const x = part => left + (right-left)*part;
  xAt = i => x(span ? Number(samples[i].t - firstTime)/Number(span) : (last ? i/last : 0.5));
  yAt = c => 226 - 214*(c-lo)/(hi-lo);
  const grid = $("grid");
  grid.replaceChildren();
  const steps = hi-lo <= 7 && hi-lo >= 3 ? hi-lo : 4;
  for (let n = 0; n <= steps; ++n) {
    const v = lo + n*(hi-lo)/steps;
    const y = yAt(v);
    grid.append(svgElement("line",{x1:left,y1:y,x2:right,y2:y}));
    grid.append(svgElement("text",{x:left-11,y:y+4,"text-anchor":"end"},String(+v.toFixed(2))));
  }
  const ticks = Math.min(small ? 3 : 6,last);
  for (let i = 0; i <= ticks; ++i) {
    const ratio = ticks ? i/ticks : 0.5;
    const pos = x(ratio);
    const ns = firstTime + (ticks ? span*BigInt(i)/BigInt(ticks) : 0n);
    const text = span ? clock(ns) : "#"+String(Math.round(ratio*last)+1);
    grid.append(svgElement("line",{x1:pos,y1:12,x2:pos,y2:226,"stroke-dasharray":"3 5"}));
    grid.append(svgElement("text",{x:pos,y:252,"text-anchor":ratio === 1 ? "end" : ratio === 0 ? "start":"middle"},text));
  }
  const points = curveIndices(samples).map(i => xAt(i).toFixed(2)+","+yAt(samples[i].c).toFixed(2));
  const d = "M"+points.join(" L");
  $("curve").setAttribute("d",d);
  $("area").setAttribute("d",d+" L"+xAt(last)+" 226 L"+xAt(0)+" 226 Z");
  $("minimum").textContent = min.toFixed(2)+" °C";
  $("maximum").textContent = max.toFixed(2)+" °C";
  $("duration").textContent = clock(samples[last].t);
  $("seek").max = last;
  $("byteCount").textContent = samples.length.toLocaleString("en-US") + " × 48 B  ·  " +
    source.bytes.toLocaleString("en-US") + " B";
  $("name").textContent = isExample ? tr("虚拟温室","Greenhouse") : tr("本地记录","Local recording");
  $("source").textContent = "/lab/replay";
  $("verified").textContent = tr("CRC 已验证","CRC verified");
  update(selected);
}

function update(i) {
  const {samples} = source;
  selected = Math.min(samples.length-1, Math.max(0, i));
  const sample = samples[selected];
  $("seek").value = selected;
  $("temperature").textContent = sample.c.toFixed(2);
  $("sequence").textContent = (selected+1)+" / "+samples.length;
  $("stamp").textContent = sample.t % 1000000n === 0n ?
    (Number(sample.t / 1000000n)/1000).toFixed(3)+" s" : sample.t.toString()+" ns";
  $("time").textContent = clock(sample.t);
  $("variance").textContent = sample.variance === 0 ? tr("未知","Unknown") : sample.variance+" °C²";
  $("cursor").setAttribute("transform","translate("+xAt(selected)+" 0)");
  for (const id of ["point","halo"]) $(id).setAttribute("cy",yAt(sample.c));
  $("step").disabled = selected === samples.length-1;
  $("play").disabled = samples.length < 2;
}

function labels() {
  const playing = timer !== undefined;
  $("triangle").toggleAttribute("hidden",playing);
  $("pause").toggleAttribute("hidden",!playing);
  const label = playing ? tr("暂停","Pause") : tr("播放","Play");
  $("play").title = label;
  $("play").setAttribute("aria-label",label);
  $("step").title = tr("下一帧","Step forward");
  $("step").setAttribute("aria-label",$("step").title);
  $("seek").setAttribute("aria-label",tr("样本位置","Sample position"));
  $("speed").setAttribute("aria-label",tr("播放速度","Playback speed"));
}
function pause() {
  clearTimeout(timer);
  timer = undefined;
  labels();
}
function schedule() {
  if (selected >= source.samples.length-1) { pause(); return; }
  const gap = Number(source.samples[selected+1].t-source.samples[selected].t)/1e6;
  const delay = Math.max(16,Math.min(2000,gap/parseFloat($("speed").value)));
  timer = setTimeout(() => { update(selected+1); schedule(); }, delay);
  labels();
}
function load(bytes, builtin) {
  const next = parseRvr(bytes);
  pause();
  source = next;
  isExample = builtin;
  selected = builtin ? Math.min(next.samples.length-1,111) : 0;
  $("error").hidden = true;
  draw();
}
function example() {
  ++generation;
  load(Uint8Array.from(atob(bundledRvr), c => c.charCodeAt(0)),true);
}
function invalid() {
  $("error").textContent = tr("无法读取该文件。请选择完整的 RVR1 温度记录，最多 100,000 帧。原记录已保留。",
      "Cannot read this file. Use a complete RVR1 temperature recording with at most 100,000 frames. The previous trace is intact.");
  $("error").hidden = false;
}

async function readFile(file) {
  if (!file) return;
  const id = ++generation;
  pause();
  try {
    if (file.size < 64 || file.size > 4800016) throw Error("length");
    const bytes = new Uint8Array(await file.arrayBuffer());
    if (id === generation) load(bytes,false);
  } catch {
    if (id === generation) invalid();
  }
}

function measurements() {
  const body = $("results");
  body.replaceChildren();
  if (typeof trialMedians === "undefined") return;
  for (const entry of trialMedians) {
    const trNode = document.createElement("tr");
    const cells = [entry.platform, entry.mode, ...entry.us.map(x=>x.toFixed(3)),
      entry.throughput.toLocaleString("en-US"), entry.cpu.toFixed(1), entry.mib.toFixed(2)];
    for (const value of cells) {
      const td = document.createElement("td");
      td.textContent = value;
      trNode.appendChild(td);
    }
    body.appendChild(trNode);
  }
}

document.querySelectorAll("[data-en]").forEach(node => { node.dataset.zh = node.textContent; });
function translate(lang) {
  language = lang;
  document.documentElement.lang = language === "en" ? "en" : "zh-CN";
  document.querySelectorAll("[data-en]").forEach(node => { node.textContent = node.dataset[language]; });
  $("lang").textContent = tr("English","中文");
  if (!$("error").hidden) invalid();
  labels();
  draw();
}
$("lang").onclick = () => translate(tr("en","zh"));
$("open").onclick = () => $("file").click();
$("reset").onclick = example;
$("file").onchange = event => { readFile(event.target.files[0]); event.target.value = ""; };
$("play").onclick = () => {
  if (timer !== undefined) { pause(); return; }
  if (selected === source.samples.length-1) update(0);
  schedule();
};
$("step").onclick = () => { pause(); update(selected+1); };
$("speed").onchange = () => { if (timer !== undefined) { pause(); schedule(); } };
$("seek").oninput = event => { pause(); update(Number(event.target.value)); };
$("chart").onclick = event => {
  pause();
  const target = new DOMPoint(event.clientX,event.clientY).matrixTransform($("chart").getScreenCTM().inverse());
  let low = 0, high = source.samples.length-1;
  while (low < high) {
    const mid = (low+high) >> 1;
    if (xAt(mid) < target.x) low = mid+1;
    else high = mid;
  }
  if (low && Math.abs(xAt(low-1)-target.x) < Math.abs(xAt(low)-target.x)) --low;
  update(low);
};
window.addEventListener("resize", () => { if (source) draw(); });
document.addEventListener("visibilitychange", () => { if (document.hidden) pause(); });
example();
translate(location.hash === "#en" ? "en" : "zh");
measurements();
