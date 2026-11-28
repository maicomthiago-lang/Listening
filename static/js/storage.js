const DB_NAME = "ouvetag";
const DB_VERSION = 1;
const isNative = Boolean(window.Capacitor?.isNativePlatform?.());

function openWebDb() {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open(DB_NAME, DB_VERSION);
    request.onupgradeneeded = () => {
      const db = request.result;
      if (!db.objectStoreNames.contains("history")) {
        const store = db.createObjectStore("history", {keyPath: "id", autoIncrement: true});
        store.createIndex("created_at", "created_at");
      }
    };
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });
}

async function makeNativeStore() {
  const {CapacitorSQLite, SQLiteConnection} = await import("@capacitor-community/sqlite");
  const sqlite = new SQLiteConnection(CapacitorSQLite);
  const db = await sqlite.createConnection(DB_NAME, false, "no-encryption", DB_VERSION, false);
  await db.open();
  await db.execute(`CREATE TABLE IF NOT EXISTS history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    remote_id INTEGER,
    title TEXT NOT NULL,
    artist TEXT NOT NULL,
    album TEXT DEFAULT '',
    cover TEXT DEFAULT '',
    year TEXT DEFAULT '',
    confidence REAL DEFAULT 0,
    source TEXT DEFAULT '',
    folder TEXT DEFAULT '',
    yt_url TEXT DEFAULT '',
    status TEXT DEFAULT 'pending',
    created_at TEXT NOT NULL
  )`);

  return {
    async save(row) {
      const result = await db.run(
        `INSERT INTO history (remote_id,title,artist,album,cover,year,confidence,source,folder,yt_url,status,created_at)
         VALUES (?,?,?,?,?,?,?,?,?,?,?,?)`,
        [row.remote_id, row.title, row.artist, row.album, row.cover, row.year,
          row.confidence, row.source, row.folder, row.yt_url, row.status, row.created_at]
      );
      return result.changes?.lastId;
    },
    async list() {
      return (await db.query("SELECT * FROM history ORDER BY id DESC LIMIT 500")).values || [];
    },
    async get(id) {
      return (await db.query("SELECT * FROM history WHERE id=?", [Number(id)])).values?.[0] || null;
    },
    async clear() { await db.execute("DELETE FROM history"); },
    async update(id, values) {
      await db.run("UPDATE history SET folder=?,yt_url=?,status=? WHERE id=?",
        [values.folder || "", values.yt_url || "", values.status || "pending", Number(id)]);
    },
  };
}

async function makeWebStore() {
  const db = await openWebDb();
  function transact(mode, action) {
    return new Promise((resolve, reject) => {
      const tx = db.transaction("history", mode);
      const request = action(tx.objectStore("history"));
      request.onsuccess = () => resolve(request.result);
      request.onerror = () => reject(request.error);
      tx.onabort = () => reject(tx.error);
    });
  }
  return {
    save: row => transact("readwrite", store => store.add(row)),
    list: async () => (await transact("readonly", store => store.getAll())).sort((a,b) => b.id-a.id).slice(0,500),
    get: id => transact("readonly", store => store.get(Number(id))),
    clear: () => transact("readwrite", store => store.clear()),
    update: async (id, values) => {
      const old = await transact("readonly", store => store.get(Number(id)));
      if (old) await transact("readwrite", store => store.put({...old, ...values, id:Number(id)}));
    },
  };
}

window.ouvetagStorageReady = (isNative ? makeNativeStore() : makeWebStore()).then(store => {
  window.ouvetagHistory = {
    save: async record => {
      const row = {
        remote_id: record.id ?? null,
        title: record.title || "",
        artist: record.artist || "",
        album: record.album || "",
        cover: record.cover || "",
        year: record.year || "",
        confidence: record.confidence || 0,
        source: record.source || "",
        folder: record.folder || "",
        yt_url: record.yt_url || "",
        status: record.status || "pending",
        created_at: record.created_at || new Date().toISOString(),
      };
      const id = await store.save(row);
      return {...row, id};
    },
    list: () => store.list(),
    get: id => store.get(id),
    clear: () => store.clear(),
    update: (id, values) => store.update(id, values),
  };
  window.dispatchEvent(new Event("ouvetag-storage-ready"));
  return window.ouvetagHistory;
});
