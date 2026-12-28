"""Private processing attempt. Publish only after a successful process exit."""
import os
import subprocess
import sys
from pathlib import Path

from game import review_game, write_json
from reel import render


def checkpoint(folder, percent):
    tmp = folder/'stage.tmp'
    tmp.write_text(str(percent))
    tmp.replace(folder/'progress')


def pipeline(folder, number, reel, colour='white'):
    video = folder.parent/'source.mp4'
    def model(key):
        path = Path(os.environ[key]).resolve(strict=True)
        if not path.is_file():
            raise ValueError(key)
        return path
    checkpoint(folder,15)
    if colour == 'black':
        from black_gold import analyze as black_analysis
        result = black_analysis(video,model('PB_OCR'),number,os.getenv('PB_DEVICE','cpu'),
                                lambda pct: checkpoint(folder,pct))
    elif colour == 'maroon':
        from maroon import studio_analysis
        result = studio_analysis(video, model('PB_YOLOX'), model('PB_OCR'), number,
                                 os.getenv('PB_DEVICE','cpu'), lambda pct: checkpoint(folder,pct))
    elif colour != 'white':
        raise ValueError('Unknown jersey colour')
    elif os.getenv('PB_YOLOX'):
        from broadcast import analyze
        result = analyze(video,folder/'analysis',number,model('PB_YOLOX'),model('PB_OCR'),
                         os.getenv('PB_DEVICE','cpu'),lambda percent: checkpoint(folder,percent),
                         cache_root=folder.parent/'scan-cache',
                         continuity=os.getenv('PB_CONTINUITY')=='1')
        if os.getenv('PB_BLUE_LINE')=='1':
            from blue_line import review_cues
            result['review_cues'] = review_cues(video,result)
        if (os.getenv('PB_RECHECK')=='1' and os.getenv('PB_CONTINUITY')=='1'
                and len(number)==2 and result.get('ocr_frames')
                and result['frames']<=30*result['fps']
                and result['width']<=1920 and result['height']<=1080):
            from jersey_recheck import review, review_windows
            from broadcast import Numbers
            reader = Numbers(model('PB_OCR'),os.getenv('PB_DEVICE','cpu')).reader
            result['unconfirmed_windows'] = review_windows(review(video,folder/'analysis',reader),result)
    else:
        result = review_game(video,folder/'analysis',model('PB_YOLO'),number,
                             int(os.getenv('PB_STRIDE','3')),
                             model('PB_PARSEQ') if os.getenv('PB_PARSEQ') else None,
                             model('PB_DIGITS') if number=='19' and os.getenv('PB_DIGITS') else None)
    checkpoint(folder,75)
    if reel and result['points']:
        raw = folder/'raw'
        expected = render(video,result,raw,context=True)
        checkpoint(folder,90)
        subprocess.run(['ffmpeg','-nostdin','-v','error','-xerror','-i',str(raw/'review.mp4'),
                        '-an','-c:v','libx264','-pix_fmt','yuv420p','-movflags','+faststart',
                        str(folder/'review.mp4')],check=True)
        count = subprocess.check_output(['ffprobe','-v','error','-count_frames','-select_streams','v:0',
                 '-show_entries','stream=nb_read_frames','-of','csv=p=0',str(folder/'review.mp4')])
        if int(count)!=expected:
            raise ValueError('Incomplete reel')
        (raw/'sources.json').replace(folder/'sources.json')
        (raw/'review.mp4').unlink()
    write_json(folder/'studio.json',result)


if __name__=='__main__':
    pipeline(Path(sys.argv[1]),sys.argv[2],sys.argv[3]=='1',sys.argv[4] if len(sys.argv)>4 else 'white')
