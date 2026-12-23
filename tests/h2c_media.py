"""H2-C – synthetische Testmedien. Kleine Dateien liegen fertig in tests/web/h2b (VP9/Opus) und tests/web/h2c (H.264/AAC, vp9_fs: VP9/Opus);
die große Datei wird bei Bedarf mit ffmpeg erzeugt (deterministisch, im Temp-Verzeichnis zwischengespeichert).

Inhalt aller H.264/AAC-Dateien: Testbild, zu jeder vollen Sekunde ein weißes Bild (40 ms) und gleichzeitig ein 1-kHz-Ton
(50 ms) – damit lässt sich der Bild-Ton-Gleichlauf messen. H.264 High mit B-Frames (Kompositionszeiten, Schnittliste),
AAC-LC (Vorlauf 1024 Proben, Schnittliste). Erzeugung der kleinen Dateien (zur Nachvollziehbarkeit):
  V="testsrc2=s=320x180:r=25:d=40,drawbox=x=0:y=0:w=iw:h=ih:color=white:t=fill:enable='lt(mod(t\\,1)\\,0.04)'"
  A="aevalsrc='if(lt(mod(t\\,1)\\,0.05)\\,0.8*sin(2*PI*1000*t)\\,0)':s=48000:d=40"
  ffmpeg -f lavfi -i "$V" -f lavfi -i "$A" -c:v libx264 -profile:v high -preset medium -g 50 -bf 3 -b:v 180k \\
         -c:a aac -b:a 64k -map_metadata -1 -fflags +bitexact -movflags +faststart avc_fs.mp4
  ffmpeg -i avc_fs.mp4 -c copy -map_metadata -1 -fflags +bitexact avc_tail.mp4
  ffmpeg -i avc_fs.mp4 -c copy -map_metadata -1 -fflags +bitexact -movflags frag_keyframe+empty_moov+default_base_moof avc_frag.mp4
Gleicher Inhalt als VP9/Opus (Opus mit Vorlauf und Schnittliste) für die Bild-Ton-Messung (test_h2c_av_sync_ext.py):
  ffmpeg -f lavfi -i "$V" -f lavfi -i "$A" -c:v libvpx-vp9 -b:v 180k -g 50 -deadline good -cpu-used 4 -row-mt 1 \
         -c:a libopus -b:a 64k -map_metadata -1 -fflags +bitexact -movflags +faststart vp9_fs.mp4
"""
import os, shutil, subprocess, tempfile

LARGE_SECONDS = 120


def large():
    """Große H.264/AAC-Datei (1280×720, 120 s, ~3 Mbit/s, Index vorn). → Pfad oder None (ffmpeg fehlt)."""
    out = os.path.join(tempfile.gettempdir(), 'kadri-h2c-large-v1.mp4')
    if os.path.exists(out) and os.path.getsize(out) > 10 << 20:
        return out
    if not shutil.which('ffmpeg'):
        return None
    v = ("testsrc2=s=1280x720:r=25:d=%d,drawbox=x=0:y=0:w=iw:h=ih:color=white:t=fill:enable='lt(mod(t\\,1)\\,0.04)'" % LARGE_SECONDS)
    a = "aevalsrc='if(lt(mod(t\\,1)\\,0.05)\\,0.8*sin(2*PI*1000*t)\\,0)':s=48000:d=%d" % LARGE_SECONDS
    tmp = out + '.part.mp4'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', v, '-f', 'lavfi', '-i', a, '-c:v', 'libx264', '-profile:v', 'high',
                    '-preset', 'veryfast', '-g', '50', '-bf', '3', '-b:v', '3M', '-maxrate', '3M', '-bufsize', '6M', '-c:a', 'aac', '-b:a', '128k',
                    '-map_metadata', '-1', '-fflags', '+bitexact', '-movflags', '+faststart', tmp], check=True)
    os.replace(tmp, out)
    return out


# ---------- H2-C R1 / Sprungprüfung ----------
TC_BITS, TC_W, TC_H = 16, 40, 24   # Zeitmarke: 16 Felder à 40×24 px oben links, Feld k = Bit k der Bildnummer (weiß = 1)


def large_tc():
    """Wie large(), zusätzlich mit sichtbarer Zeitmarke (Bildnummer binär oben links, 25 fps) – für die unabhängige
    Bildprüfung nach Sprüngen (h2c_ui.read_frame: Zeit aus dem gezeigten Bild, nicht aus dem Player). → Pfad oder None."""
    out = os.path.join(tempfile.gettempdir(), 'kadri-h2c-large-tc-v1.mp4')
    if os.path.exists(out) and os.path.getsize(out) > 10 << 20:
        return out
    if not shutil.which('ffmpeg'):
        return None
    v = ("testsrc2=s=1280x720:r=25:d=%d,drawbox=x=0:y=0:w=iw:h=ih:color=white:t=fill:enable='lt(mod(t\\,1)\\,0.04)'" % LARGE_SECONDS)
    tc = ("color=black:s=%dx%d:r=25:d=%d,format=yuv420p,geq=lum='255*mod(floor(N/pow(2\\,floor(X/%d)))\\,2)':cb=128:cr=128"
          % (TC_BITS * TC_W, TC_H, LARGE_SECONDS, TC_W))
    a = "aevalsrc='if(lt(mod(t\\,1)\\,0.05)\\,0.8*sin(2*PI*1000*t)\\,0)':s=48000:d=%d" % LARGE_SECONDS
    tmp = out + '.part.mp4'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', v, '-f', 'lavfi', '-i', tc, '-f', 'lavfi', '-i', a,
                    '-filter_complex', '[0:v][1:v]overlay=0:0:shortest=1[v]', '-map', '[v]', '-map', '2:a',
                    '-c:v', 'libx264', '-profile:v', 'high', '-preset', 'veryfast', '-g', '50', '-bf', '3', '-b:v', '3M', '-maxrate', '3M',
                    '-bufsize', '6M', '-c:a', 'aac', '-b:a', '128k', '-map_metadata', '-1', '-fflags', '+bitexact', '-movflags', '+faststart', tmp], check=True)
    os.replace(tmp, out)
    return out


def colors():
    """Rote und blaue H.264/AAC-Datei gleichen Aufbaus (320×180, 80 s, 25 fps, Schlüsselbild je Sekunde) – Gast- bzw.
    Sitzungsfassung für die R1-Prüfung. Gleiche Länge erzwungen (sonst eine free-Box am Ende der kürzeren – gültiges MP4).
    → {'red': Pfad, 'blue': Pfad} oder None."""
    d = tempfile.gettempdir()
    out = {c: os.path.join(d, 'kadri-h2c-%s-v1.mp4' % c) for c in ('red', 'blue')}
    if all(os.path.exists(p) for p in out.values()) and os.path.getsize(out['red']) == os.path.getsize(out['blue']):
        return out
    if not shutil.which('ffmpeg'):
        return None
    for c, p in out.items():
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'color=c=%s:s=320x180:r=25:d=80' % c, '-f', 'lavfi',
                        '-i', 'sine=frequency=440:duration=80', '-c:v', 'libx264', '-threads', '1', '-qp', '22', '-g', '25', '-bf', '0',
                        '-sc_threshold', '0', '-c:a', 'aac', '-map_metadata', '-1', '-fflags', '+bitexact', '-movflags', '+faststart', p + '.part.mp4'],
                       check=True)
        os.replace(p + '.part.mp4', p)
    a, b = (os.path.getsize(out[c]) for c in ('red', 'blue'))
    if a != b:
        short, long_ = (out['red'], out['blue']) if a < b else (out['blue'], out['red'])
        n = abs(a - b)
        pad = {short: n + 8, long_: 8} if n < 8 else {short: n}   # free-Box braucht mindestens 8 Bytes
        for p, k in pad.items():
            with open(p, 'ab') as f:
                f.write(k.to_bytes(4, 'big') + b'free' + bytes(k - 8))
    assert os.path.getsize(out['red']) == os.path.getsize(out['blue'])
    return out


def duration(path):
    """Referenzdauer aus der Datei (ffprobe), unabhängig vom Player. → Sekunden oder None."""
    if not shutil.which('ffprobe'):
        return None
    r = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', path], capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        return None


def original_hls(media):
    from pathlib import Path
    # Die Seite muss vor dem Tipp über natives HLS laufen. Für die positiven
    # Controllerfälle muss es dasselbe Medium wie in der späteren MP4 sein.
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        (folder / 'input.mp4').write_bytes(media)
        subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-i', 'input.mp4', '-c', 'copy',
                        '-f', 'hls', '-hls_segment_type', 'fmp4', '-hls_time', '4',
                        '-hls_playlist_type', 'vod', '-hls_fmp4_init_filename', 'o-init.mp4',
                        '-hls_segment_filename', 'o-%03d.m4s', 'orig.m3u8'], cwd=tmp, check=True)
        return {p.name: p.read_bytes() for p in folder.iterdir() if p.name != 'input.mp4'}
