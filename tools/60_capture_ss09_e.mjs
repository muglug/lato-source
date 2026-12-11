// Capture at native 2x resolution through Chrome's DevTools pipe.
import { spawn } from 'node:child_process';
import { mkdtemp, readFile, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
const page = new URL('../output/ss09-e/index.html', import.meta.url);
const profile = await mkdtemp(join(tmpdir(), 'ss09-proof-'));
const chrome = spawn('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  ['--headless', '--disable-lcd-text', '--remote-debugging-pipe', '--user-data-dir=' + profile],
  { stdio: ['ignore', 'ignore', 'ignore', 'pipe', 'pipe'] });
let seq = 0, buffer = '', sessionId;
const pending = new Map();
chrome.stdio[4].setEncoding('utf8').on('data', chunk => {
  buffer += chunk;
  let end;
  while ((end = buffer.indexOf('\0')) >= 0) {
    const packet = JSON.parse(buffer.slice(0, end));
    buffer = buffer.slice(end + 1);
    pending.get(packet.id)?.(packet);
    pending.delete(packet.id);
  }
});
function call(method, params = {}) {
  const id = ++seq;
  return new Promise((resolve, reject) => {
    pending.set(id, p => p.error ? reject(Error(p.error.message)) : resolve(p.result));
    chrome.stdio[3].write(JSON.stringify({ id, method, params, sessionId }) + '\0');
  });
}
async function evaluate(expression) {
  const r = await call('Runtime.evaluate', { expression, awaitPromise:true, returnByValue:true });
  if (r.exceptionDetails) throw Error(r.exceptionDetails.exception.description);
  return r.result.value;
}
try {
  const { targetId } = await call('Target.createTarget', { url:'about:blank' });
  ({ sessionId } = await call('Target.attachToTarget', { targetId, flatten:true }));
  await call('Emulation.setDeviceMetricsOverride', {width:1384, height:860, deviceScaleFactor:2, mobile:false});
  await call('Page.navigate', { url:page.href });
  while (!(await evaluate("document.readyState === 'complete' && !!document.querySelector('.hero')")))
    await new Promise(resolve => setTimeout(resolve, 50));
  const rects = await evaluate(`(async()=>{
    await document.fonts.ready;
    if ([...document.fonts].some(f=>f.status !== 'loaded')) throw Error('Font load failed');
    return [...document.querySelectorAll('.hero')].map(s=>{let r=s.getBoundingClientRect();return {x:r.x,y:r.y+2,width:48,height:24,scale:1}});
  })()`);
  let html = await readFile(page, 'utf8');
  async function setSize(size) {
    await evaluate(`slider.value = ${size}; slider.dispatchEvent(new Event('input'));
      new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r(true))))`);
  }
  const rasters = {};
  for (let size = 15; size <= 20; size++) {
    await setSize(size);
    rasters[size] = [];
    for (const clip of rects) {
      const {data} = await call('Page.captureScreenshot', {clip});
      rasters[size].push(data);
    }
  }
  html = html.replace(/(<script id="rasters" type="application\/json">).*?(<\/script>)/,
    '$1'+JSON.stringify(rasters)+'$2');
  await writeFile(page, html);
  await evaluate(`Object.assign(rasters, ${JSON.stringify(rasters)})`);
  for (const size of [15,20,18]) {
    await setSize(size);
    const valid = await evaluate(`(async()=>{
      await Promise.all([...document.images].map(i=>i.decode()));
      return document.querySelector('#value').value === '${size} px' &&
        [...document.images].every(i=>i.naturalWidth === 96) &&
        [...document.querySelectorAll('.sample')].every(s=>getComputedStyle(s).fontSize === '${size}px');
    })()`);
    if (!valid) throw Error('Slider or image verification failed at '+size);
  }
  const {data} = await call('Page.captureScreenshot');
  await writeFile(new URL('chrome-18px-2x.png',page),Buffer.from(data,'base64'));
} finally {
  chrome.kill();
  await new Promise(resolve=>chrome.once('exit',resolve));
  await rm(profile,{recursive:true,force:true,maxRetries:4});
}
