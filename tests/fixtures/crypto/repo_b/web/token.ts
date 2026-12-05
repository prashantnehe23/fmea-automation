import crypto from "crypto";
import https from "https";

export function legacyDigest(s: string) {
  return crypto.createHash('sha1').update(s).digest('hex');
}

export function generateToken() {
  return Math.random().toString(36);
}

export const agent = new https.Agent({ rejectUnauthorized: false });

export function seal(key: Buffer, iv: Buffer) {
  return crypto.createCipheriv('aes-256-gcm', key, iv);
}
