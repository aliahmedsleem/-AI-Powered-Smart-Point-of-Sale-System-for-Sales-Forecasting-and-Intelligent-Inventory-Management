import {useEffect,useRef,useState} from 'react'
import {BrowserMultiFormatReader} from '@zxing/browser'
import {ScanBarcode} from 'lucide-react'
export default function CameraBarcode({onScan,disabled=false,once=false}:{onScan:(code:string)=>void;disabled?:boolean;once?:boolean}){
 const [active,setActive]=useState(false),[status,setStatus]=useState('')
 const callback=useRef(onScan)
 callback.current=onScan
 useEffect(()=>{
  if(!active||disabled)return
  let cancelled=false,stream:MediaStream|undefined,controls:{stop:()=>void}|undefined
  let last='',seen=0
  const video=document.createElement('video')
  video.muted=true;video.playsInline=true
  const stop=()=>{controls?.stop();stream?.getTracks().forEach(t=>t.stop());video.srcObject=null}
  async function start(){
   try{
    if(!navigator.mediaDevices?.getUserMedia)throw new Error('Camera requires localhost or HTTPS')
    stream=await navigator.mediaDevices.getUserMedia({video:{facingMode:{ideal:'environment'}},audio:false})
    if(cancelled){stop();return}
    const reader=new BrowserMultiFormatReader()
    controls=await reader.decodeFromStream(stream,video,(result)=>{
     if(cancelled||!result)return
     const code=result.getText().trim(),now=Date.now()
     if(!code)return
     if(code===last&&now-seen<1500){seen=now;return}
     last=code;seen=now
     setStatus('Read: '+code);callback.current(code)
     if(once){cancelled=true;stop();setActive(false)}
    })
    if(cancelled)stop()
   }catch(e){stop();if(!cancelled){setStatus(e instanceof Error?e.message:'Camera unavailable');setActive(false)}}
  }
  setStatus('Starting camera…');void start()
  return ()=>{cancelled=true;stop()}
 },[active,disabled,once])
 useEffect(()=>{if(disabled)setActive(false)},[disabled])
 return <div className="camera-barcode"><button type="button" className="btn" disabled={disabled} aria-pressed={active} onClick={()=>{setActive(v=>!v);setStatus('')}}><ScanBarcode size={17}/>{active?'Stop camera':'Scan with camera'}</button><small role="status">{status|| (active?'Camera scanning':'Camera off')}</small></div>
}
