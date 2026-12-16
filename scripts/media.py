"""Local review files for a selected video. Does not publish or contact a service."""
import argparse, json, subprocess, shutil, wave, re
from pathlib import Path
def ff(tool,*args):
    exe=shutil.which(tool)
    if not exe:raise SystemExit('缺少 '+tool)
    return subprocess.run([exe,'-v','error',*map(str,args)],check=True,capture_output=True,timeout=900).stdout
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('video',type=Path);ap.add_argument('output',type=Path)
    ap.add_argument('--speech',action='store_true')
    ap.add_argument('--at',type=float,nargs='+')
    args=ap.parse_args();v=args.video.resolve();out=args.output.resolve()
    if not v.is_file() or v.suffix.lower() not in {'.mp4','.mov','.m4v','.mkv','.webm','.avi'}:
        raise SystemExit('只接受指定的本地视频文件')
    if out.exists():raise SystemExit('请指定一个不存在的新目录，防止覆盖')
    flags=['-protocol_whitelist','file','-format_whitelist','mov,matroska,webm,avi']
    info=json.loads(ff('ffprobe',*flags,'-show_entries','format=duration:stream=codec_type','-of','json',v))
    duration=float(info['format']['duration'])
    if not 0<duration<86400:raise SystemExit('时长异常')
    ts=args.at or sorted(set([0.0,max(duration-.12,0)]+[i*duration/ min(48,max(1,int(duration+0.99))) for i in range(min(48,max(1,int(duration+0.99))))]))
    if not all(0<=t<duration for t in ts):raise SystemExit('复查时间点超出视频范围')
    out.mkdir(parents=True)
    def grab(*a):return ff('ffmpeg','-nostdin','-n',*flags,*a)
    log={'duration_seconds':duration,'frames':{},'audio':any(s['codec_type']=='audio' for s in info['streams']),'transcribed':False}
    for i,sec in enumerate(ts):
        dest=out/f'{i:03d}_{sec:.3f}s.jpg'
        grab('-ss',sec,'-i',v,'-map','0:v:0','-frames:v',1,'-q:v',2,dest)
        if dest.is_file():log['frames'][dest.name]=sec
    if not log['frames']:raise SystemExit('未提取画面')
    def save():(out/'review.json').write_text(json.dumps(log,ensure_ascii=False,indent=2),encoding='utf8')
    save()
    if args.speech and log['audio']:
        model=Path.home()/'.cache/whisper/base.pt'
        if not model.is_file():raise SystemExit('本地没有 base.pt，已保留抽帧，未下载模型')
        import whisper,hashlib
        expected=whisper._MODELS['base'].split('/')[-2]
        if not re.fullmatch('[0-9a-f]{64}',expected) or hashlib.sha256(model.read_bytes()).hexdigest()!=expected:
            raise SystemExit('本地语音模型校验失败，未运行转写')
        wav=out/'speech.wav'
        grab('-i',v,'-map','0:a:0','-ac','1','-ar','16000','-c:a','pcm_s16le',wav)
        m=whisper.load_model(str(model),device='cpu')
        data=m.transcribe(str(wav),language='zh',fp16=False,verbose=None)
        log['speech']=[{'start':s['start'],'end':s['end'],'text':s['text']} for s in data['segments']]
        log['transcribed']=True;save()
    print('frames',len(log['frames']),'audio',log['audio'],'transcribed',log['transcribed'])
if __name__=='__main__':main()

