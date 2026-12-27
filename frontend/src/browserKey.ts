// Browser-local key pair. Only the public point and request signatures leave the browser.
const encoder = new TextEncoder()
const hex = (bytes: ArrayBuffer) =>
  Array.from(new Uint8Array(bytes), (b) =>
    b.toString(16).padStart(2, '0'),
  ).join('')
let cached: Promise<CryptoKeyPair | undefined> | undefined
let offset = 0

export function syncClock(time: unknown) {
  const value = Number(time)
  if (Number.isFinite(value) && value > 0) offset = value * 1000 - Date.now()
}

async function readKey(create: boolean) {
  const db = await new Promise<IDBDatabase>((resolve, reject) => {
    const open = indexedDB.open('recall-device', 1)
    open.onupgradeneeded = () => open.result.createObjectStore('keys')
    open.onsuccess = () => resolve(open.result)
    open.onerror = () => reject(open.error)
    open.onblocked = () => reject(new Error('Device storage blocked'))
  })
  try {
    const lookup = () =>
      new Promise<CryptoKeyPair | undefined>((resolve, reject) => {
        const req = db.transaction('keys').objectStore('keys').get('browser')
        req.onsuccess = () => resolve(req.result)
        req.onerror = () => reject(req.error)
      })
    const existing = await lookup()
    if (existing || !create) return existing
    const pair = await crypto.subtle.generateKey(
      { name: 'ECDSA', namedCurve: 'P-256' },
      false,
      ['sign', 'verify'],
    )
    // Two tabs signing in together must use the same key. Never overwrite the winner.
    await new Promise<void>((resolve, reject) => {
      const tx = db.transaction('keys', 'readwrite')
      const store = tx.objectStore('keys')
      const req = store.get('browser')
      req.onsuccess = () => {
        if (!req.result) store.add(pair, 'browser')
      }
      tx.oncomplete = () => resolve()
      tx.onabort = () => reject(tx.error)
    })
    return await lookup()
  } finally {
    db.close()
  }
}

export async function browserProof(
  method: string,
  path: string,
  data: unknown,
) {
  if (!window.isSecureContext || !crypto.subtle || data instanceof FormData)
    return
  const login = path === '/login' || path === '/register'
  try {
    if (!cached || login) cached = readKey(login)
    const pair = await cached
    if (!pair) return
    const point = hex(await crypto.subtle.exportKey('raw', pair.publicKey))
    const nonce = hex(crypto.getRandomValues(new Uint8Array(16)).buffer)
    const time = Math.floor((Date.now() + offset) / 1000)
    const content = login
      ? (data as Record<string, string>)[
          path === '/register' ? 'code' : 'username'
        ]
      : (JSON.stringify(data) ?? '')
    const digest = hex(
      await crypto.subtle.digest('SHA-256', encoder.encode(content)),
    )
    const url = new URL('/api' + path, location.origin)
    const message = [
      'RECALL-1',
      time,
      nonce,
      method.toUpperCase(),
      url.pathname + url.search,
      digest,
    ].join('\n')
    const signature = await crypto.subtle.sign(
      { name: 'ECDSA', hash: 'SHA-256' },
      pair.privateKey,
      encoder.encode(message),
    )
    return [point, time, nonce, hex(signature)].join('.')
  } catch {
    // The server rejects unsigned student requests. Administrators can still sign in.
    cached = undefined
    return
  }
}
