// language: Java 11+, file: android_app/src/com/jarvis/os/EdgeNeuralTts.java, target: Android 7-15 & Desktop JVM
// 100% Zero-API-Key, Zero-Dependency Microsoft Edge Studio Neural Turkish TTS Engine (tr-TR-AhmetNeural & tr-TR-EmelNeural)
package com.jarvis.os;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.ArrayList;
import java.util.Base64;
import java.util.List;
import java.util.Locale;
import java.util.UUID;
import javax.net.ssl.SSLSocket;
import javax.net.ssl.SSLSocketFactory;

public final class EdgeNeuralTts {
    private static final String HOST = "speech.platform.bing.com";
    private static final int PORT = 443;
    private static final String TRUSTED_TOKEN = "6A5AA1D4EAFF4E9FB37E23D68491D6F4";
    private static final String SEC_MS_GEC_VER = "2-143.0.3650.75";
    private static final long WIN_EPOCH = 11644473600L;
    private static final long MASK32 = 0xFFFFFFFFL;

    private static final int[] SHA_K = new int[]{
            0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
            0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
            0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
            0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
            0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
            0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
            0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
            0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2
    };
    private static final int[] SHA_INIT = new int[]{
            0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19
    };
    private static final int[] SHA_STATE = new int[]{
            0xfd9fbea2, 0x91243ce7, 0xbe499094, 0xcd2e1e0a, 0x6c006f49, 0x04bd35ab, 0xfeb0a7e4, 0x03effbd2
    };
    private static final int[] SHA_SCHED = new int[]{
            0xeb24bf9e, 0x1558691f, 0xa0c09ee2, 0x0cfa32ba, 0xa622ee8c, 0xd1dd9491, 0xc0dd25a0,
            0xf9e70ab6, 0xf0c31573, 0x7058ce4e, 0x7188e606, 0x00e5ab33, 0xd258b060, 0x72766564
    };

    private static int rotr32(int x, int n) { return (x >>> n) | (x << (32 - n)); }
    private static int sig0(int x) { return rotr32(x, 7) ^ rotr32(x, 18) ^ (x >>> 3); }
    private static int sig1(int x) { return rotr32(x, 17) ^ rotr32(x, 19) ^ (x >>> 10); }

    private static int[] shaRounds(int[] st, int[] w, int firstRound) {
        int a = st[0], b = st[1], c = st[2], d = st[3], e = st[4], f = st[5], g = st[6], h = st[7];
        for (int i = firstRound; i < 64; i++) {
            int k = (firstRound == 14 && i == 14) ? 0xc9dc06a7 : SHA_K[i];
            int s1 = rotr32(e, 6) ^ rotr32(e, 11) ^ rotr32(e, 25);
            int ch = g ^ (e & (f ^ g));
            int t1 = h + s1 + ch + k + w[i];
            int s0 = rotr32(a, 2) ^ rotr32(a, 13) ^ rotr32(a, 22);
            int maj = (a & b) | (c & (a | b));
            h = g; g = f; f = e; e = d + t1; d = c; c = b; b = a; a = t1 + s0 + maj;
        }
        return new int[]{a, b, c, d, e, f, g, h};
    }

    private static byte[] sha256V2Digest(byte[] data) {
        int[] w0 = new int[64];
        w0[14] = ((data[0] & 0xFF) << 16) | ((data[1] & 0xFF) << 8) | (data[2] & 0xFF);
        w0[15] = ((data[3] & 0xFF) << 24) | ((data[4] & 0xFF) << 16) | ((data[5] & 0xFF) << 8) | (data[6] & 0xFF);
        for (int i = 16; i < 30; i++) {
            int v = SHA_SCHED[i - 16];
            if (i - 2 >= 14) v += (i == 16) ? (sig1(w0[i - 2]) ^ 0x000b92c0) : sig1(w0[i - 2]);
            if (i - 7 >= 14) v += w0[i - 7];
            if (i - 15 >= 14) v += (i == 29) ? (sig0(w0[i - 15]) ^ 0x059c0b80) : sig0(w0[i - 15]);
            w0[i] = v;
        }
        w0[30] = sig1(w0[28]) + w0[23] + sig0(w0[15]) + w0[14] + 0xc9dc06a7 - SHA_K[14];
        for (int i = 31; i < 64; i++) w0[i] = sig1(w0[i - 2]) + w0[i - 7] + sig0(w0[i - 15]) + w0[i - 16];
        int[] r0 = shaRounds(SHA_STATE, w0, 14);
        int[] state = new int[8];
        for (int i = 0; i < 8; i++) state[i] = SHA_INIT[i] + r0[i];

        int totalLen = 57 + data.length;
        int remLen = data.length - 7;
        int padZeros = ((55 - totalLen) % 64 + 64) % 64;
        byte[] padded = new byte[remLen + 1 + padZeros + 8];
        System.arraycopy(data, 7, padded, 0, remLen);
        padded[remLen] = (byte) 0x80;
        long bitLen = (long) totalLen * 8L;
        for (int i = 0; i < 8; i++) padded[padded.length - 1 - i] = (byte) ((bitLen >>> (i * 8)) & 0xFF);

        int[] w = new int[64];
        for (int off = 0; off < padded.length; off += 64) {
            for (int i = 0; i < 16; i++) {
                int p = off + i * 4;
                w[i] = ((padded[p] & 0xFF) << 24) | ((padded[p + 1] & 0xFF) << 16) | ((padded[p + 2] & 0xFF) << 8) | (padded[p + 3] & 0xFF);
            }
            for (int i = 16; i < 64; i++) w[i] = sig1(w[i - 2]) + w[i - 7] + sig0(w[i - 15]) + w[i - 16];
            int[] r = shaRounds(state, w, 0);
            for (int i = 0; i < 8; i++) state[i] += r[i];
        }
        byte[] out = new byte[32];
        for (int i = 0; i < 8; i++) {
            out[i * 4] = (byte) (state[i] >>> 24);
            out[i * 4 + 1] = (byte) (state[i] >>> 16);
            out[i * 4 + 2] = (byte) (state[i] >>> 8);
            out[i * 4 + 3] = (byte) state[i];
        }
        return out;
    }

    private static final long CS64_FACTOR = 0x82893933L;
    private static final long CS64_ADJ0 = 0xF2F90B1AL;
    private static final long CS64_ADJ1 = 0x0B1A0000L;
    private static final long[][] CS64_COEFFS = new long[][]{
            {0xE82E91B1L, 0xB32700D0L}, {0x44DE24C6L, 0x88DFF51DL},
            {0x3BEB65BCL, 0x29514038L}, {0xC89C5933L, 0xB328CBDFL},
            {0x8D1EC211L, 0xD405B4D5L}, {0x314EF5D5L, 0x26E55F3CL},
            {0xE92491B1L, 0x607801C6L}, {0xF0A5B9D5L, 0x82B2C1FBL},
            {0x06064CF3L, 0xFA51A3DAL}, {0xDA79FA60L, 0x207CC464L},
            {0xBED20560L, 0x3C3C74F3L}, {0x89F9C9F8L, 0xD2D14B61L},
            {0x35FA38C6L, 0xBB04A2C1L}, {0xCB49E3C6L, 0xC5626167L}
    };

    private static long rol16(long v) {
        v &= MASK32;
        return ((v << 16) | (v >>> 16)) & MASK32;
    }

    private static long readLe32(byte[] b, int off) {
        return (b[off] & 0xFFL)
                | ((b[off + 1] & 0xFFL) << 8)
                | ((b[off + 2] & 0xFFL) << 16)
                | ((b[off + 3] & 0xFFL) << 24);
    }

    private static String toHexUpper(byte[] b) {
        StringBuilder sb = new StringBuilder(b.length * 2);
        for (byte x : b) {
            sb.append(String.format(Locale.US, "%02X", x & 0xFF));
        }
        return sb.toString();
    }

    private static volatile long clockSkewSec = 0L;

    public static String generateSecMsGecV2() throws Exception {
        long secs = (System.currentTimeMillis() / 1000L) + clockSkewSec + WIN_EPOCH;
        secs -= (secs % 300L);
        long ticks = secs * 10_000_000L;
        byte[] data = (ticks + TRUSTED_TOKEN).getBytes(StandardCharsets.US_ASCII);
        byte[] digest = sha256V2Digest(data);

        long keyA = readLe32(digest, 0) | 1L;
        long keyB = readLe32(digest, 4) | 1L;
        long f0 = (keyA * CS64_FACTOR) & MASK32;
        long f1 = (keyB * CS64_FACTOR) & MASK32;

        List<Long> terms = new ArrayList<>();
        List<Long> offsets = new ArrayList<>();
        for (int i = 0; i < CS64_COEFFS.length; i++) {
            terms.add((CS64_COEFFS[i][0] * (i % 2 == 0 ? f0 : f1)) & MASK32);
            offsets.add(CS64_COEFFS[i][1]);
        }

        byte[] pref = new byte[1 + data.length];
        pref[0] = 0;
        System.arraycopy(data, 0, pref, 1, data.length);
        int padLen = (4 - (pref.length % 4)) % 4;
        byte[] padded = new byte[pref.length + padLen];
        System.arraycopy(pref, 0, padded, 0, pref.length);

        List<Long> words = new ArrayList<>();
        for (int i = 0; i < padded.length; i += 4) words.add(readLe32(padded, i));
        if (words.size() % 2 != 0) words.add(0L);

        for (int i = 0; i < words.size(); i++) {
            long w = words.get(i);
            long term = (w * (i % 2 == 0 ? keyA : keyB)) & MASK32;
            long off = (rol16(w) * (i % 2 == 0 ? 0xEF0569FBL : 0xC31713DBL)) & MASK32;
            if (i == 0) {
                term = (term + ((CS64_ADJ0 * f0) & MASK32)) & MASK32;
                off = (off + CS64_ADJ1) & MASK32;
            }
            terms.add(term);
            offsets.add(off);
        }

        long swapAcc = 0, swapLast = 0, state = 0, acc = 0;
        for (int i = 0; i < terms.size(); i += 2) {
            long x = terms.get(i), y = terms.get(i + 1);
            long t = rol16((offsets.get(i) + x) & MASK32);
            long q = (t * 0x76F50F34L) & MASK32;
            swapAcc = (swapAcc + ((rol16(q) * 0xC3EFEA97L + q) & MASK32)) & MASK32;
            t = rol16((offsets.get(i + 1) + y) & MASK32);
            q = (t * 0x1881CE3CL) & MASK32;
            swapLast = (rol16(q) * 0x35BD1EC9L + q) & MASK32;
            swapAcc = (swapAcc + swapLast) & MASK32;

            state = (state * keyA + x) & MASK32;
            state = (rol16(state) * 0xCF98B111L) & MASK32;
            state = (rol16(state) * 0x87085B9FL) & MASK32;
            state = (rol16(state) * 0x12CEB96DL) & MASK32;
            state = (rol16(state) * 0x257E1D83L) & MASK32;
            acc = (acc + state) & MASK32;
            t = (state * keyB + y) & MASK32;
            t = (rol16(t) * 0xA27416F5L) & MASK32;
            t = (rol16(t) * 0xD38396FFL) & MASK32;
            state = (rol16((rol16(t) * 0x7C932B89L) & MASK32) * 0xBFA49F69L) & MASK32;
            acc = (acc + state) & MASK32;
        }

        long w0 = (swapLast ^ state) & MASK32;
        long w1 = (swapAcc ^ acc) & MASK32;
        byte[] cs = new byte[]{
                (byte) (w0 & 0xFF), (byte) ((w0 >>> 8) & 0xFF), (byte) ((w0 >>> 16) & 0xFF), (byte) ((w0 >>> 24) & 0xFF),
                (byte) (w1 & 0xFF), (byte) ((w1 >>> 8) & 0xFF), (byte) ((w1 >>> 16) & 0xFF), (byte) ((w1 >>> 24) & 0xFF)
        };
        return toHexUpper(cs) + "-" + toHexUpper(digest);
    }

    private static void writeWsTextFrame(OutputStream out, String text) throws Exception {
        byte[] payload = text.getBytes(StandardCharsets.UTF_8);
        byte[] mask = new byte[4];
        new SecureRandom().nextBytes(mask);
        out.write(0x81); // FIN + Text
        if (payload.length < 126) {
            out.write(0x80 | payload.length);
        } else if (payload.length < 65536) {
            out.write(0x80 | 126);
            out.write((payload.length >>> 8) & 0xFF);
            out.write(payload.length & 0xFF);
        } else {
            out.write(0x80 | 127);
            for (int i = 7; i >= 0; i--) out.write((int) ((payload.length >>> (i * 8)) & 0xFF));
        }
        out.write(mask);
        byte[] masked = new byte[payload.length];
        for (int i = 0; i < payload.length; i++) masked[i] = (byte) (payload[i] ^ mask[i & 3]);
        out.write(masked);
        out.flush();
    }

    private static byte[] readExact(InputStream in, int n) throws Exception {
        byte[] buf = new byte[n];
        int off = 0;
        while (off < n) {
            int r = in.read(buf, off, n - off);
            if (r < 0) return null;
            off += r;
        }
        return buf;
    }

    private static String escapeXml(String s) {
        return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\"", "&quot;").replace("'", "&apos;");
    }

    public static byte[] synthesizeMp3(String rawText, String chip) {
        byte[] first = synthesizeMp3Attempt(rawText, chip, true);
        if (first != null) return first;
        return synthesizeMp3Attempt(rawText, chip, false);
    }

    private static byte[] synthesizeMp3Attempt(String rawText, String chip, boolean allowSkewRetry) {
        if (rawText == null || rawText.trim().isEmpty()) return null;
        String text = rawText.trim();
        if (text.length() > 750) text = text.substring(0, 750);

        String ch = chip == null ? "jarvis" : chip.toLowerCase(Locale.US);
        String voice = "tr-TR-AhmetNeural";
        String pitch = "-3Hz";
        String rate = "+5%";
        if ("friday".equals(ch)) {
            voice = "tr-TR-EmelNeural";
            pitch = "+3Hz";
            rate = "+6%";
        } else if ("ultron".equals(ch)) {
            voice = "tr-TR-AhmetNeural";
            pitch = "-16Hz";
            rate = "-4%";
        }

        SSLSocket sock = null;
        try {
            String gec = generateSecMsGecV2();
            String connId = UUID.randomUUID().toString().replace("-", "");
            String path = "/consumer/speech/synthesize/readaloud/edge/v1?TrustedClientToken=" + TRUSTED_TOKEN
                    + "&Sec-MS-GEC=" + gec
                    + "&Sec-MS-GEC-Version=" + SEC_MS_GEC_VER
                    + "&ConnectionId=" + connId;

            sock = (SSLSocket) SSLSocketFactory.getDefault().createSocket(HOST, PORT);
            sock.setSoTimeout(7000);
            sock.startHandshake();

            byte[] keyBytes = new byte[16];
            new SecureRandom().nextBytes(keyBytes);
            String wsKey = Base64.getEncoder().encodeToString(keyBytes);

            String req = "GET " + path + " HTTP/1.1\r\n"
                    + "Host: " + HOST + "\r\n"
                    + "Upgrade: websocket\r\n"
                    + "Connection: Upgrade\r\n"
                    + "Sec-WebSocket-Key: " + wsKey + "\r\n"
                    + "Sec-WebSocket-Version: 13\r\n"
                    + "Origin: chrome-extension://jdiccldimpdaibmpdkjnbmckianbfold\r\n"
                    + "Pragma: no-cache\r\n"
                    + "Cache-Control: no-cache\r\n"
                    + "User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36 Edg/143.0.0.0\r\n\r\n";

            OutputStream out = sock.getOutputStream();
            InputStream in = sock.getInputStream();
            out.write(req.getBytes(StandardCharsets.US_ASCII));
            out.flush();

            // Read HTTP 101 Switching Protocols response headers
            ByteArrayOutputStream hdrBuf = new ByteArrayOutputStream();
            int prev3 = 0, prev2 = 0, prev1 = 0, cur;
            while ((cur = in.read()) != -1) {
                hdrBuf.write(cur);
                if (prev3 == '\r' && prev2 == '\n' && prev1 == '\r' && cur == '\n') break;
                prev3 = prev2; prev2 = prev1; prev1 = cur;
            }
            String respHdr = hdrBuf.toString("ISO-8859-1");
            if (!respHdr.contains("101")) {
                if (allowSkewRetry) {
                    for (String line : respHdr.split("\r\n")) {
                        if (line.toLowerCase(Locale.US).startsWith("date:")) {
                            try {
                                String dStr = line.substring(5).trim();
                                java.text.SimpleDateFormat sdf = new java.text.SimpleDateFormat("EEE, dd MMM yyyy HH:mm:ss zzz", Locale.US);
                                java.util.Date srvDate = sdf.parse(dStr);
                                if (srvDate != null) {
                                    clockSkewSec = (srvDate.getTime() / 1000L) - (System.currentTimeMillis() / 1000L);
                                }
                            } catch (Exception ignored) {}
                        }
                    }
                }
                return null;
            }

            String cfgMsg = "Content-Type:application/json; charset=utf-8\r\nPath:speech.config\r\n\r\n"
                    + "{\"context\":{\"synthesis\":{\"audio\":{\"metadataoptions\":{\"sentenceBoundaryEnabled\":\"false\",\"wordBoundaryEnabled\":\"false\"},\"outputFormat\":\"audio-24khz-48kbitrate-mono-mp3\"}}}}";
            writeWsTextFrame(out, cfgMsg);

            String reqId = UUID.randomUUID().toString().replace("-", "");
            String ssml = "<speak version='1.0' xmlns='http://www.w3.org/2001/10/synthesis' xml:lang='tr-TR'>"
                    + "<voice name='" + voice + "'><prosody pitch='" + pitch + "' rate='" + rate + "'>"
                    + escapeXml(text)
                    + "</prosody></voice></speak>";
            String ssmlMsg = "X-RequestId:" + reqId + "\r\nContent-Type:application/ssml+xml\r\nPath:ssml\r\n\r\n" + ssml;
            writeWsTextFrame(out, ssmlMsg);

            ByteArrayOutputStream mp3 = new ByteArrayOutputStream();
            while (true) {
                byte[] h2 = readExact(in, 2);
                if (h2 == null) break;
                int opcode = h2[0] & 0x0F;
                boolean masked = (h2[1] & 0x80) != 0;
                long len = h2[1] & 0x7F;
                if (len == 126) {
                    byte[] ex = readExact(in, 2);
                    if (ex == null) break;
                    len = ((ex[0] & 0xFFL) << 8) | (ex[1] & 0xFFL);
                } else if (len == 127) {
                    byte[] ex = readExact(in, 8);
                    if (ex == null) break;
                    len = 0;
                    for (int i = 0; i < 8; i++) len = (len << 8) | (ex[i] & 0xFFL);
                }
                byte[] mkey = masked ? readExact(in, 4) : null;
                byte[] payload = readExact(in, (int) len);
                if (payload == null) break;
                if (masked && mkey != null) {
                    for (int i = 0; i < payload.length; i++) payload[i] ^= mkey[i & 3];
                }
                if (opcode == 8) break; // Close
                if (opcode == 1) {
                    String txt = new String(payload, StandardCharsets.UTF_8);
                    if (txt.contains("Path:turn.end")) break;
                } else if (opcode == 2 && payload.length > 2) {
                    int hdrLen = ((payload[0] & 0xFF) << 8) | (payload[1] & 0xFF);
                    int dataStart = 2 + hdrLen;
                    if (dataStart < payload.length) {
                        mp3.write(payload, dataStart, payload.length - dataStart);
                    }
                }
            }
            byte[] res = mp3.toByteArray();
            return res.length > 500 ? res : null;
        } catch (Exception ignored) {
            return null;
        } finally {
            try { if (sock != null) sock.close(); } catch (Exception ignored) {}
        }
    }

    public static void main(String[] args) throws Exception {
        System.out.println("JAVA GEC: " + generateSecMsGecV2());
        long t0 = System.currentTimeMillis();
        for (String ch : new String[]{"jarvis", "friday", "ultron"}) {
            long s = System.currentTimeMillis();
            byte[] mp3 = synthesizeMp3("Merhaba kral, sıfır API key ile stüdyo nöral ses aktif.", ch);
            System.out.println(ch + " -> " + (mp3 == null ? "NULL" : (mp3.length + " B")) + " in " + (System.currentTimeMillis() - s) + "ms");
        }
        System.out.println("Total: " + (System.currentTimeMillis() - t0) + "ms");
    }
}
