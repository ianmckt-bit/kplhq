"""Mix a music bed under the sound effects with sidechain ducking. usage: python3 -I tools/mix.py sfx.wav music.wav out.wav [music_gain=0.55] [duck=0.5]
The music dips by `duck` wherever the effects are loud, so the effects stay crisp on top of the beat."""
import sys, wave
import numpy as np
rd = lambda p: (lambda w: (np.frombuffer(w.readframes(w.getnframes()), '<i2').astype(float) / 32768, w.getframerate()))(wave.open(p))
(s, sr), (m, _) = rd(sys.argv[1]), rd(sys.argv[2]); g = float(sys.argv[4]) if len(sys.argv) > 4 else .55; dk = float(sys.argv[5]) if len(sys.argv) > 5 else .5
n = max(len(s), len(m)); s = np.pad(s, (0, n - len(s))); m = np.pad(m, (0, n - len(m)))
k = int(.03 * sr); env = np.convolve(np.abs(s), np.ones(k) / k, 'same'); env = np.convolve(env, np.ones(4 * k) / (4 * k), 'same')   # attack ~30 ms, release ~120 ms
gain = 1 - dk * np.clip(env / (np.percentile(env[env > 1e-4], 90) if (env > 1e-4).any() else 1), 0, 1)
x = s + m * g * gain; x = x / max(1e-6, np.max(np.abs(x))) * .89
w = wave.open(sys.argv[3], 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes((x * 32767).astype('<i2').tobytes()); w.close()
