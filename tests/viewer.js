// SPDX-License-Identifier: MIT
// Browser-level checks. Injected into a disposable copy by tests/viewer.py only.
(async function testViewer() {
  let checks = 0;
  const verify = (ok, label) => {
    if (!ok) throw Error(label);
    ++checks;
  };
  const delay = ms => new Promise(done=>setTimeout(done,ms));
  try {
    verify(window.innerWidth === Number(location.search.slice(1)),"viewport");
    verify($("sequence").textContent === "112 / 180","initial position");
    verify($("minimum").textContent === "20.37 °C" && $("maximum").textContent === "25.88 °C","range");
    verify($("results").children.length === 8,"benchmark table");
    verify(document.documentElement.scrollWidth <= window.innerWidth+1,"horizontal overflow");
    $("lang").click();
    verify(document.documentElement.lang === "en" && $("name").textContent === "Greenhouse","English");
    $("lang").click();
    verify(document.documentElement.lang === "zh-CN","Chinese");
    $("seek").value = 2;
    $("seek").dispatchEvent(new Event("input"));
    verify($("sequence").textContent === "3 / 180","seek");
    $("step").click();
    verify($("sequence").textContent === "4 / 180","step");
    $("speed").selectedIndex = 3;
    $("play").click();
    await delay(280);
    $("play").click();
    verify(selected >= 5 && timer === undefined,"play and pause");
    const was = selected;
    await delay(200);
    verify(selected === was,"pause held");
    const chart = $("chart").getBoundingClientRect();
    $("chart").dispatchEvent(new MouseEvent("click",{clientX:chart.left+chart.width/2,clientY:chart.top+50}));
    verify(selected>70 && selected<100,"graph select");
    const pos = selected;
    const good = Uint8Array.from(atob(bundledRvr), ch => ch.charCodeAt(0));
    const corrupt = good.slice();
    corrupt[corrupt.length-1] ^= 1;
    await readFile(new File([corrupt],"bad.rvr"));
    verify(!$("error").hidden && selected === pos,"corruption and preservation");
    await readFile(new File([good.subarray(0,28)],"short.rvr"));
    verify(!$("error").hidden && selected === pos,"length");
    await readFile(new File([new Uint8Array(4800017)],"large.rvr"));
    verify(!$("error").hidden && selected === pos,"limit");
    const data = new DataTransfer();
    data.items.add(new File([good],"local.rvr"));
    $("file").files = data.files;
    $("file").dispatchEvent(new Event("change"));
    for (let i=0; i<100 && isExample; ++i) await delay(10);
    verify($("error").hidden && selected === 0 && !isExample,"valid file input");
    const one = good.slice(0,64);
    const view = new DataView(one.buffer);
    view.setUint32(8,1,true);
    view.setUint32(12,crc32(one,0,12),true);
    await readFile(new File([one],"one.rvr"));
    verify($("play").disabled && $("step").disabled && selected===0,"single frame");
    $("reset").click();
    verify(isExample && $("sequence").textContent === "112 / 180","recover");
    verify(performance.getEntriesByType("resource").every(item=>!/^https?:/.test(item.name)),"external fetch");
    document.body.dataset.result = "pass-"+checks;
  } catch (e) {
    document.body.dataset.result = "fail-"+String(e.message).slice(0,80);
  }
  parent.postMessage({width:location.search.slice(1), result:document.body.dataset.result},"*");
})();
