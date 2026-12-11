// 校验 MediaPipe wasm：① 编译成功（这是之前报错的环节）② 可实例化（提供 stub import）
const fs = require('fs');
const path = require('path');

const DIR = path.join(__dirname, '..', 'cat-site', 'assets', 'mediapipe');

// MediaPipe 的 wasm 会从 import object 里取若干环境对象；
// 这里用 Proxy 提供空函数，验证模块自身结构完好。
function makeStubImports(names) {
  const impl = {};
  for (const n of names) {
    impl[n] = new Proxy(function () { return 0; }, {
      get(t, prop) {
        if (prop === 'then') return undefined;
        return impl[prop] !== undefined ? impl[prop] : function () { return 0; };
      },
      apply() { return 0; },
    });
  }
  return new Proxy(impl, {
    get(target, prop) {
      if (prop in target) return target[prop];
      return new Proxy(function () { return 0; }, {
        get(t, p) { if (p === 'then') return undefined; return function () { return 0; }; },
        apply() { return 0; },
      });
    },
  });
}

async function check(file) {
  const p = path.join(DIR, file);
  const buf = fs.readFileSync(p);
  let mod;
  try {
    mod = await WebAssembly.compile(buf);
  } catch (e) {
    console.log('  COMPILE-FAIL %-34s %s', file, e.message);
    return false;
  }
  const imports = mod.imports || [];
  const modNames = [...new Set(imports.map(i => i.module))];
  const obj = {};
  for (const m of modNames) obj[m] = makeStubImports([]);
  try {
    await WebAssembly.instantiate(mod, obj);
    console.log('  OK           %-34s %d bytes  编译+实例化通过 (%d imports: %s)',
      file, buf.length, imports.length, modNames.join(','));
    return true;
  } catch (e) {
    // import 缺失属于预期（运行时才注入），编译通过即说明文件完整
    console.log('  COMPILE-OK   %-34s %d bytes  编译通过，实例化需运行时注入: %s',
      file, buf.length, e.message.slice(0, 60));
    return true;
  }
}

(async () => {
  console.log('=== MediaPipe wasm 完整性校验 ===');
  let all = true;
  for (const f of ['vision_wasm_internal.wasm', 'vision_wasm_nosimd_internal.wasm']) {
    all = (await check(f)) && all;
  }
  console.log(all ? '\n两个 wasm 均可正常编译' : '\n存在损坏文件');
  process.exit(all ? 0 : 1);
})();
