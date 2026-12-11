// 在 Node 里完整跑一遍 MediaPipe HandLandmarker 初始化
// 等价于浏览器 camera-test.html 的第 4 步，能提前发现 wasm / 模型的问题
//
// MediaPipe 依赖浏览器 DOM，Node 里没有，所以先垫一层最小 DOM shim：
//   document.createElement('canvas') -> 返回带 getContext 的对象
//   OffscreenCanvas / createImageBitmap -> 基础桩
// 只为让初始化流程跑通，推理精度不在本测试范围内。

function installDomShim() {
  const makeCtx = () => ({
    canvas: null,
    getContext: () => makeCtx(),
    createImageData: (w, h) => ({ data: new Uint8ClampedArray(w * h * 4), width: w, height: h }),
    putImageData() {}, drawImage() {}, save() {}, restore() {},
    translate() {}, rotate() {}, scale() {}, clearRect() {}, fillRect() {},
    beginPath() {}, closePath() {}, moveTo() {}, lineTo() {}, arc() {},
    fill() {}, stroke() {}, setTransform() {}, resetTransform() {},
    measureText: () => ({ width: 10 }),
    fillText() {}, strokeText() {}, setLineDash() {},
  });

  const canvasProto = {
    width: 300, height: 150,
    getContext: function () { return makeCtx(); },
    toDataURL: () => 'data:image/png;base64,',
  };

  const elProto = {
    style: {},
    dataset: {},
    children: [],
    appendChild(c) { this.children.push(c); return c; },
    removeChild(c) { return c; },
    remove() {},
    setAttribute() {}, getAttribute: () => null, removeAttribute() {},
    addEventListener() {}, removeEventListener() {}, dispatchEvent() {},
    getBoundingClientRect: () => ({ top: 0, left: 0, width: 640, height: 480, right: 640, bottom: 480 }),
    focus() {}, blur() {}, click() {},
  };

  globalThis.document = {
    createElement(tag) {
      if (tag === 'canvas') return Object.assign({}, canvasProto, elProto);
      return Object.assign({}, elProto);
    },
    createElementNS(_ns, tag) {
      return globalThis.document.createElement(tag);
    },
    createTextNode: (t) => ({ textContent: t }),
    body: Object.assign({}, elProto),
    documentElement: Object.assign({}, elProto),
    head: Object.assign({}, elProto),
    addEventListener() {}, removeEventListener() {},
    getElementById: () => null,
    querySelector: () => null,
    querySelectorAll: () => [],
  };

  globalThis.window = globalThis;
  if (!globalThis.navigator) {
    Object.defineProperty(globalThis, 'navigator', {
      value: { userAgent: 'node' }, configurable: true, writable: true,
    });
  }
  globalThis.HTMLCanvasElement = function () {};
  globalThis.HTMLVideoElement = function () {};
  globalThis.HTMLImageElement = function () {};
  globalThis.ImageData = function (w, h) {
    return { data: new Uint8ClampedArray(w * h * 4), width: w, height: h };
  };
  globalThis.ImageBitmap = function () {};
}

installDomShim();

const { FilesetResolver, HandLandmarker } = await import(
  '../cat-site/assets/mediapipe/vision_bundle.js'
);

const WASM_DIR = new URL('../cat-site/assets/mediapipe/', import.meta.url).href;
const MODEL = new URL('../cat-site/assets/mediapipe/hand_landmarker.task', import.meta.url).href;

console.log('=== MediaPipe 初始化自测 ===\n');

try {
  console.log('[1/3] 解析 wasm 文件集…');
  const fileset = await FilesetResolver.forVisionTasks(WASM_DIR);
  console.log('      ✓ wasm 文件集就绪');

  console.log('[2/3] 加载手部模型（CPU delegate）…');
  const t0 = Date.now();
  const lm = await HandLandmarker.createFromOptions(fileset, {
    baseOptions: { modelAssetPath: MODEL, delegate: 'CPU' },
    runningMode: 'VIDEO',
    numHands: 2,
  });
  console.log('      ✓ 模型加载成功，用时 %s 秒', ((Date.now() - t0) / 1000).toFixed(1));

  console.log('[3/3] 推理调用测试…');
  const res = lm.detectForVideo({ video: null, width: 640, height: 480 }, 0);
  console.log('      ✓ 推理调用正常，返回 %d 个手部', (res.landmarks || []).length);

  lm.close();
  console.log('\n全部通过 —— 浏览器端第 4 步应该不会再报错');
} catch (e) {
  console.error('\n✕ 失败:', e.message);
  console.error(e.stack);
  process.exit(1);
}
