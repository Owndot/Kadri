"""Generate two independent, synthetic HLS posts. Local FFmpeg only."""
from pathlib import Path
import subprocess
import sys


def generate(directory):
    for post, color, frequency in (('a', 'red', 440), ('b', 'blue', 880)):
        out = directory / post
        out.mkdir(parents=True, exist_ok=True)

        def ff(*args):
            subprocess.run(['ffmpeg', '-v', 'error', '-nostdin', '-y', *args], cwd=out, check=True)

        video = ['-c:v', 'libx264', '-profile:v', 'main', '-level:v', '3.0', '-pix_fmt', 'yuv420p',
                 '-threads', '1', '-preset', 'veryfast', '-g', '75', '-sc_threshold', '0']
        ff('-f', 'lavfi', '-i', f'color={color}:size=640x360:rate=25:duration=36',
           '-f', 'lavfi', '-i', f'sine=frequency={frequency}:sample_rate=48000:duration=36',
           '-vf', "drawbox=x=0:y=0:w=24:h=24:color=white:t=fill:enable='lt(mod(t,1),0.2)'",
           *video, '-c:a', 'aac', '-b:a', '64k', '-movflags', '+faststart', 'source.mp4')
        for name, args in [('lo', ['-an', '-vf', 'scale=320:180', *video]),
                           ('hi', ['-an', '-c:v', 'copy']),
                           ('audio', ['-vn', '-c:a', 'copy']),
                           ('direkt', ['-c', 'copy'])]:
            ff('-i', 'source.mp4', *args, '-f', 'hls', '-hls_time', '3', '-hls_playlist_type', 'vod',
               '-hls_segment_filename', name + '%02d.ts', name + '.m3u8')
        (out / 'index.m3u8').write_text('''#EXTM3U
#EXT-X-VERSION:3
#EXT-X-MEDIA:TYPE=AUDIO,GROUP-ID="sound",NAME="Ton",DEFAULT=YES,AUTOSELECT=YES,URI="audio.m3u8"
#EXT-X-STREAM-INF:BANDWIDTH=200000,RESOLUTION=320x180,CODECS="avc1.4d401e,mp4a.40.2",AUDIO="sound"
lo.m3u8
#EXT-X-STREAM-INF:BANDWIDTH=450000,RESOLUTION=640x360,CODECS="avc1.4d401e,mp4a.40.2",AUDIO="sound"
hi.m3u8
''')


if __name__ == '__main__':
    generate(Path(sys.argv[1]))
