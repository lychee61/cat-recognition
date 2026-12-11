// 撸猫区完整回归测试：热区命中 + 激光笔追光
const list = await (await fetch('http://127.0.0.1:9222/json/list')).json();
const t = list.find(x => x.type === 'page');
const ws = new WebSocket(t.webSocketDebuggerUrl);
let id = 0; const p = new Map(); const errors = [];
const send = (m, pa = {}) => new Promise((r, j) => { const i = ++id; p.set(i, { r, j }); ws.send(JSON.stringify({ id: i, method: m, params: pa })); });
ws.addEventListener('message', e => {
  const m = JSON.parse(e.data);
  if (m.method === 'Runtime.exceptionThrown') errors.push(m.params.exceptionDetails?.exception?.description || m.params.exceptionDetails?.text);
  if (m.id && p.has(m.id)) { const { r, j } = p.get(m.id); p.delete(m.id); m.error ? j(new Error(m.error.message)) : r(m.result); }
});
await new Promise(r => ws.addEventListener('open', r));
await send('Runtime.enable'); await send('Page.enable');
await send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 900, deviceScaleFactor: 1, mobile: false });
await send('Page.navigate', { url: 'http://localhost:8765/index.html' });
await new Promise(r => setTimeout(r, 4200));
await send('Runtime.evaluate', { expression: `document.getElementById('petGame').scrollIntoView({block:'center'})` });
await new Promise(r => setTimeout(r, 800));

// ===== 1. 热区命中测试：每个热区中心点应命中自己 =====
console.log('=== 热区命中测试 ===');
for (const pose of ['idle', 'happy', 'nuzzle']) {
  await send('Runtime.evaluate', { expression: `setPose('${pose}'); 'ok'` });
  await new Promise(r => setTimeout(r, 600));
  const r = await send('Runtime.evaluate', {
    expression: `(()=>{
      const file = document.getElementById('petImg').src.split('/').pop();
      const m = HS_MAP[file];
      const st = document.getElementById('catStage').getBoundingClientRect();
      const img = document.getElementById('petImg');
      const ir = img.getBoundingClientRect();
      const res = [];
      for (const id of ['hsHead','hsBack','hsBelly']) {
        const a = m[id];
        // 热区中心在容器内的坐标
        const nx = (a[0]+a[2]/2)/100, ny = (a[1]+a[3]/2)/100;
        // 换算成图片内百分比，验证是否落在猫身上
        const ix = ((st.left+st.width*nx)-ir.left)/ir.width*100;
        const iy = ((st.top+st.height*ny)-ir.top)/ir.height*100;
        res.push(id+'=图片内('+ix.toFixed(0)+','+iy.toFixed(0)+')');
      }
      return JSON.stringify({file:file, imgSize:ir.width.toFixed(0)+'x'+ir.height.toFixed(0), res:res});
    })()`, returnByValue: true });
  const d = JSON.parse(r.result.value);
  console.log('  ' + d.file.padEnd(16) + d.imgSize.padEnd(10) + d.res.join('  '));
}

// ===== 2. 激光笔测试 =====
console.log('\n=== 激光笔测试 ===');
await send('Runtime.evaluate', { expression: `document.getElementById('laserBtn').click()` });
await new Promise(r => setTimeout(r, 600));

const vb = await send('Runtime.evaluate', {
  expression: `(()=>{const r=document.getElementById('catStage').getBoundingClientRect();return JSON.stringify({x:r.left,y:r.top,w:r.width,h:r.height})})()`,
  returnByValue: true });
const B = JSON.parse(vb.result.value);
const cx = B.x + B.w / 2, cy = B.y + B.h / 2;

// 慢速 → 盯光
for (let i = 0; i < 14; i++) {
  await send('Input.dispatchMouseEvent', { type: 'mouseMoved', x: cx - 120 + i * 5, y: cy - 70 + i * 3, buttons: 0 });
  await new Promise(r => setTimeout(r, 55));
}
await new Promise(r => setTimeout(r, 300));
let s = await send('Runtime.evaluate', {
  expression: `JSON.stringify({
    光点: document.getElementById('laserDot').style.left+' , '+document.getElementById('laserDot').style.top,
    猫类名: document.getElementById('petFigure').className,
    倾斜: document.getElementById('petFigure').style.getPropertyValue('--track-r'),
    拖尾: document.querySelectorAll('.laser-trail').length
  })`, returnByValue: true });
console.log('  慢速移动:', s.result.value);

// 快划 → 扑击
const before = await send('Runtime.evaluate', { expression: `document.getElementById('affNum').textContent`, returnByValue: true });
for (let i = 0; i < 10; i++) {
  await send('Input.dispatchMouseEvent', { type: 'mouseMoved', x: cx - 200 + i * 44, y: cy - 130 + i * 28, buttons: 0 });
  await new Promise(r => setTimeout(r, 14));
}
await new Promise(r => setTimeout(r, 400));
s = await send('Runtime.evaluate', {
  expression: `JSON.stringify({
    好感度: '${before.result.value}'+' -> '+document.getElementById('affNum').textContent,
    气泡: document.getElementById('purrBubble').textContent,
    气泡可见: document.getElementById('purrBubble').className,
    爱心: document.querySelectorAll('.heart-particle').length
  })`, returnByValue: true });
console.log('  快速划动:', s.result.value);

// 关闭清理
await send('Runtime.evaluate', { expression: `document.getElementById('laserBtn').click()` });
await new Promise(r => setTimeout(r, 400));
s = await send('Runtime.evaluate', {
  expression: `JSON.stringify({ 按钮: document.getElementById('laserBtn').textContent, 猫: document.getElementById('petFigure').className })`,
  returnByValue: true });
console.log('  关闭:', s.result.value);

console.log('\nJS 异常:', errors.length ? errors.join('\n') : '无 ✓');
ws.close();
