import assert from "node:assert/strict";
import "fake-indexeddb/auto";

globalThis.window = {dispatchEvent() {}};
await import("../static/js/storage.js");
const history = await window.ouvetagStorageReady;

const saved = await history.save({
  id: 37, title: "Test track", artist: "Test artist", album: "Test album",
  confidence: 0.95, source: "test",
});
assert.equal(saved.id, 1);
assert.equal(saved.remote_id, 37);
assert.equal((await history.list()).length, 1);
assert.equal((await history.get(saved.id)).title, "Test track");

await history.update(saved.id, {folder: "saved", status: "downloaded"});
assert.equal((await history.get(saved.id)).status, "downloaded");
await history.clear();
assert.deepEqual(await history.list(), []);
console.log("PWA IndexedDB storage: save, list, get, update, clear OK");
