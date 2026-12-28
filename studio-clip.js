// Local, silent, constant-rate analysis copy. Never send the original oversized file.
import {Muxer,ArrayBufferTarget} from './vendor/mp4-muxer/index.js';

export async function prepareClip(file, start, duration, progress, signal, white=false, sampleRate=5){
  if(!window.VideoEncoder || !window.VideoFrame)
    throw Error('Local compression needs a browser with video encoding. Try desktop Chrome or choose an MP4 under 3 MB.');
  const src=document.createElement('video');
  src.muted=true;
  src.playsInline=true;
  const url=URL.createObjectURL(file);
  let encoder, failure;
  function wait(event){
    return new Promise((resolve,reject)=>{
      function finish(error){
        clearTimeout(timeout);
        src.removeEventListener(event,done);
        src.removeEventListener('error',failed);
        signal.removeEventListener('abort',aborted);
        error?reject(error):resolve();
      }
      const done=()=>finish(), failed=()=>finish(Error('Cannot read this video. Choose another MP4.'));
      const aborted=()=>finish(Error('Preparation cancelled. Nothing uploaded.'));
      const timeout=setTimeout(failed,12000);
      src.addEventListener(event,done);
      src.addEventListener('error',failed);
      signal.addEventListener('abort',aborted);
    });
  }
  try{
    const loaded=wait('loadeddata');
    src.src=url;
    await loaded;
    const fps=white ? (sampleRate===10?10:5) : 30;
    const scale=Math.min(1,(white?960:1280)/src.videoWidth,(white?540:720)/src.videoHeight);
    const width=2*Math.round(src.videoWidth*scale/2), height=2*Math.round(src.videoHeight*scale/2);
    const frames=Math.floor(Math.min(30,duration,src.duration-start)*fps);
    if(frames<1)throw Error('Move the playhead earlier in the video.');
    const canvas=document.createElement('canvas');
    canvas.width=width;canvas.height=height;
    const ctx=canvas.getContext('2d',{alpha:false});
    const config={codec:'avc1.42001f',width,height,framerate:fps,latencyMode:'realtime',
      bitrate:Math.min(2800000,Math.floor(19000000*fps/frames)),avc:{format:'avc'}};
    if(!(await VideoEncoder.isConfigSupported(config)).supported)
      throw Error('This browser cannot create an H.264 copy. Try desktop Chrome or choose a smaller MP4.');
    const target=new ArrayBufferTarget();
    const mux=new Muxer({target,video:{codec:'avc',width,height,frameRate:fps},fastStart:'in-memory'});
    encoder=new VideoEncoder({output:(chunk,meta)=>mux.addVideoChunk(chunk,meta),error:e=>{failure=e;}});
    encoder.configure(config);
    for(let i=0;i<frames;i++){
      if(signal.aborted)throw Error('Preparation cancelled. Nothing uploaded.');
      if(failure)throw failure;
      // loadeddata can fire before the first frame is drawable. Seek just
      // inside the sample, including frame zero, to avoid boundary rounding.
      const time=start+i/fps+.001;
      const seeked=wait('seeked');
      src.currentTime=time;
      await seeked;
      if(src.seeking||src.readyState<2||Math.abs(src.currentTime-time)>.5/fps)
        throw Error('Cannot confirm clip timing. Choose another MP4.');
      ctx.drawImage(src,0,0,width,height);
      const timestamp=Math.round(i*1e6/fps);
      const frame=new VideoFrame(canvas,{timestamp,duration:Math.round((i+1)*1e6/fps)-timestamp});
      try{encoder.encode(frame,{keyFrame:i%(3*fps)===0});}finally{frame.close();}
      if(encoder.encodeQueueSize>10)await encoder.flush();
      if(i%5===0)progress(Math.round((i+1)*100/frames));
    }
    await encoder.flush();
    if(failure)throw failure;
    mux.finalize();
    if(target.buffer.byteLength>3000000)throw Error('The copy still exceeds 3 MB. Select a shorter section.');
    return new File([target.buffer],'analysis-clip.mp4',{type:'video/mp4'});
  }finally{
    if(encoder && encoder.state!=='closed')encoder.close();
    src.removeAttribute('src');src.load();URL.revokeObjectURL(url);
  }
}
