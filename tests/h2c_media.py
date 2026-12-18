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
