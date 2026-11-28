import collections, platform, subprocess, tempfile, wave
import numpy as np


class Capture:
    """Ring buffer de loopback/microfone com gate de volume."""

    def __init__(self, settings):
        self.s = settings
        self.sr = 48000
        self.buf = collections.deque(maxlen=self.sr * 40)
        self.stream = None
        self.gate = 0.005

    def _cb(self, indata, frames, t, status):
        self.buf.extend(indata[:, 0].astype(np.float32).copy())

    @staticmethod
    def _sounddevice():
        try:
            import sounddevice as sd
        except (ImportError, OSError) as exc:
            raise RuntimeError(
                "Local audio capture is unavailable on this server; use the device microphone."
            ) from exc
        return sd

    def _device(self, sd):
        if self.s.device:
            return self.s.device
        sysname = platform.system()
        for idx, dev in enumerate(sd.query_devices()):
            name = dev["name"].lower()
            if sysname == "Linux" and "monitor" in name:
                return idx
            if sysname == "Windows" and "loopback" in name and dev["max_input_channels"] > 0:
                return idx
            if sysname == "Darwin" and "blackhole" in name:
                return idx
        return None

    def start(self):
        if self.stream:
            return
        sd = self._sounddevice()
        self.stream = sd.InputStream(device=self._device(sd), channels=1,
                                     samplerate=self.sr, callback=self._cb)
        self.stream.start()

    def stop(self):
        if self.stream:
            self.stream.stop()
            self.stream.close()
            self.stream = None
        self.buf.clear()

    def loudness(self, seconds=1.5) -> float:
        n = int(self.sr * seconds)
        data = np.array(list(self.buf)[-n:], dtype=np.float32)
        return float(np.sqrt(np.mean(data ** 2))) if data.size else 0.0

    def grab_wav(self, seconds=None) -> str | None:
        seconds = seconds or self.s.segment_seconds
        data = np.array(list(self.buf)[-int(self.sr * seconds):], dtype=np.float32)
        if data.size < self.sr * 3:
            return None
        pcm = (np.clip(data, -1, 1) * 32767).astype(np.int16)
        raw = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
        with wave.open(raw.name, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(self.sr)
            w.writeframes(pcm.tobytes())
        out = raw.name.replace(".wav", ".16k.wav")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", raw.name,
                        "-ac", "1", "-ar", "16000", out], check=True)
        return out
