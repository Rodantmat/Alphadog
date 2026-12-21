// Minimal CBOR decoder (RFC 8949) sufficient for WebAuthn attestationObject / COSE keys. Maps decode to Map.
export function decodeCbor(buf) {
  const u8 = buf instanceof Uint8Array ? buf : new Uint8Array(buf);
  const dv = new DataView(u8.buffer, u8.byteOffset, u8.byteLength);
  let p = 0;
  const arg = (ai) => {
    if (ai < 24) return ai;
    if (ai === 24) return u8[p++];
    if (ai === 25) { const v = dv.getUint16(p); p += 2; return v; }
    if (ai === 26) { const v = dv.getUint32(p); p += 4; return v; }
    if (ai === 27) { const v = Number(dv.getBigUint64(p)); p += 8; return v; }
    throw new Error("cbor: unsupported length");
  };
  const item = (depth) => {
    if (depth > 16 || p >= u8.length) throw new Error("cbor: malformed");
    const ib = u8[p++], major = ib >> 5, ai = ib & 31;
    if (major === 7) { if (ai === 20) return false; if (ai === 21) return true; if (ai === 22 || ai === 23) return null; throw new Error("cbor: unsupported simple"); }
    const n = arg(ai);
    switch (major) {
      case 0: return n;
      case 1: return -1 - n;
      case 2: { if (p + n > u8.length) throw new Error("cbor: truncated"); const v = u8.slice(p, p + n); p += n; return v; }
      case 3: { if (p + n > u8.length) throw new Error("cbor: truncated"); const v = new TextDecoder().decode(u8.slice(p, p + n)); p += n; return v; }
      case 4: { const a = []; for (let i = 0; i < n; i++) a.push(item(depth + 1)); return a; }
      case 5: { const m = new Map(); for (let i = 0; i < n; i++) { const k = item(depth + 1); m.set(k, item(depth + 1)); } return m; }
      default: throw new Error("cbor: unsupported major");
    }
  };
  const v = item(0);
  return v;
}
// decodeCbor consumes one item; callers that need trailing bytes (authData credentialPublicKey) use decodeFirst.
export function decodeFirst(buf) {
  const u8 = buf instanceof Uint8Array ? buf : new Uint8Array(buf);
  // find the encoded length by re-encoding walk
  let p = 0;
  const skip = () => {
    const ib = u8[p++], major = ib >> 5, ai = ib & 31;
    if (major === 7) return;
    let n = ai;
    if (ai === 24) n = u8[p++]; else if (ai === 25) { n = (u8[p] << 8) | u8[p + 1]; p += 2; } else if (ai === 26) { n = ((u8[p] << 24) | (u8[p + 1] << 16) | (u8[p + 2] << 8) | u8[p + 3]) >>> 0; p += 4; } else if (ai >= 27) throw new Error("cbor: unsupported length");
    if (major === 2 || major === 3) p += n;
    else if (major === 4) for (let i = 0; i < n; i++) skip();
    else if (major === 5) for (let i = 0; i < 2 * n; i++) skip();
  };
  skip();
  return { value: decodeCbor(u8.slice(0, p)), length: p };
}
