/**
 * 通过 CDP（Chrome DevTools Protocol）给指定来源预授权摄像头权限
 * 用法：node grant_camera.js <url> [cdpPort]
 *
 * 原理：
 *   1. 连到浏览器暴露的 CDP 端口，找到 page target
 *   2. 建立 WebSocket，发送 Browser.grantPermissions
 *      { permissions: ['videoCapture'], origin: 'http://localhost:8765' }
 *   3. 权限写进浏览器 profile，之后访问该站点不再弹授权框
 */
const url = process.argv[2] || 'http://localhost:8765/index.html';
const cdpPort = Number(process.argv[3] || 9222);

(async () => {
  // 1. 找 target
  const listRes = await fetch(`http://127.0.0.1:${cdpPort}/json/list`);
  const tabs = await listRes.json();
  const target = tabs.find(t => t.type === 'page');
  if (!target) {
    console.error('✗ 没有找到页面 target');
    process.exit(1);
  }
  const origin = new URL(url).origin;

  // 2. 建 WebSocket
  const ws = new WebSocket(target.webSocketDebuggerUrl);
  let id = 0;
  const pending = new Map();

  const send = (method, params = {}) => new Promise((resolve, reject) => {
    const msgId = ++id;
    pending.set(msgId, { resolve, reject });
    ws.send(JSON.stringify({ id: msgId, method, params }));
  });

  ws.addEventListener('message', ev => {
    const msg = JSON.parse(ev.data);
    if (msg.id && pending.has(msg.id)) {
      const { resolve, reject } = pending.get(msg.id);
      pending.delete(msg.id);
      msg.error ? reject(new Error(msg.error.message)) : resolve(msg.result);
    }
  });

  await new Promise((resolve, reject) => {
    ws.addEventListener('open', resolve);
    ws.addEventListener('error', reject);
  });

  // 3. 授予摄像头权限
  try {
    await send('Browser.grantPermissions', {
      origin,
      permissions: ['videoCapture', 'audioCapture'],
    });
    console.log(`✓ 已为 ${origin} 授予摄像头权限`);
  } catch (e) {
    console.error('✗ 授权失败:', e.message);
    ws.close();
    process.exit(1);
  }

  // 4. 顺带把权限策略设为允许（有些版本需要）
  try {
    await send('Browser.setPermission', {
      permission: { name: 'video-capture' },
      setting: 'granted',
      origin,
    });
  } catch (e) {
    // 某些版本不支持该命令，忽略
  }

  ws.close();
})().catch(e => {
  console.error('✗ 失败:', e.message);
  process.exit(1);
});
