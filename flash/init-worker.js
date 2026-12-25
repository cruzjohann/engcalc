// Reads CoolProp's fluid library away from the page, then sends the finished memory back. See engine.js.
import Module from './coolprop.js';
import { startCoolProp } from './engine.js?v=20261225';

self.onmessage = async ({ data: module }) => {
  try {
    const { cp, exports } = await startCoolProp(Module, module, (bytes) => self.postMessage({ mem: bytes }));
    self.postMessage({ mem: exports.memory.buffer.byteLength });
    cp.get_global_param_string('FluidsList');
    const mem = new Uint8Array(exports.memory.buffer);
    let used = mem.length;
    while (used > 0 && mem[used - 1] === 0) used--;
    const snapshot = mem.slice(0, Math.min(mem.length, Math.ceil(used / 65536) * 65536)).buffer;
    self.postMessage({ snapshot }, [snapshot]);
  } catch (e) { self.postMessage({ error: String(e && e.message || e) }); }
};
