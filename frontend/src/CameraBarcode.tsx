import {useEffect,useRef,useState} from 'react'
import {BrowserMultiFormatReader} from '@zxing/browser'
import {ScanBarcode} from 'lucide-react'
type NativeReader={detect:(source:HTMLVideoElement)=>Promise<{rawValue:string}[]>}
type NativeConstructor={new(options:{formats:string[]}):NativeReader;getSupportedFormats:()=>Promise<string[]>}
export default function CameraBarcode({onScan,disabled=false,once=false}:{onScan:(code:string)=>void;disabled?:boolean;once?:boolean}){
 const [active,setActive]=useState(false),[status,setStatus]=useState('')
 const callback=useRef(onScan)
 callback.current=onScan
 useEffect(()=>{
  if(!active||disabled)return
  let cancelled=false,stream:MediaStream|undefined,controls:{stop:()=>void}|undefined
  let last='',seen=0,timer:ReturnType<typeof setTimeout>|undefined
  const video=document.createElement('video')
  video.muted=true;video.playsInline=true
  const stop=()=>{clearTimeout(timer);controls?.stop();stream?.getTracks().forEach(t=>t.stop());video.srcObject=null}
  async function start(){
   try{
    if(!navigator.mediaDevices?.getUserMedia)throw new Error('Camera requires localhost or HTTPS')
    stream=await navigator.mediaDevices.getUserMedia({video:{facingMode:{ideal:'environment'},width:{ideal:1280},height:{ideal:720},frameRate:{ideal:30,max:30}},audio:false})
    if(cancelled){stop();return}
    const accept=(raw:string)=>{
     if(cancelled)return
     const code=raw.trim(),now=Date.now()
     if(!code)return
     if(code===last&&now-seen<900){seen=now;return}
     last=code;seen=now
     setStatus('Read: '+code);callback.current(code)
     if(once){cancelled=true;stop();setActive(false)}
    }
    const fallback=async()=>{
     if(cancelled)return
     const reader=new BrowserMultiFormatReader(undefined,{delayBetweenScanAttempts:80,delayBetweenScanSuccess:120})
     setStatus('Scanning · ZXing')
     controls=await reader.decodeFromStream(stream!,video,result=>{if(result)accept(result.getText())})
     if(cancelled)stop()
    }
    const Native=(window as unknown as {BarcodeDetector?:NativeConstructor}).BarcodeDetector
    if(Native){
     try{
      const supported=await Native.getSupportedFormats()
      const formats=['ean_13','ean_8','upc_a','upc_e','code_128','code_39','qr_code','data_matrix'].filter(x=>supported.includes(x))
      if(!formats.length)throw new Error('No native formats')
      const detector=new Native({formats})
      if(cancelled)return
      video.srcObject=stream
      await video.play()
      if(cancelled)return
      setStatus('Scanning · Native')
      const tick=async()=>{
       if(cancelled)return
       try{
        if(video.readyState>=2){
         const results=await detector.detect(video)
         if(!cancelled&&results.length)accept(results[0].rawValue)
        }
        if(!cancelled)timer=setTimeout(tick,65)
       }catch{
        if(!cancelled)try{await fallback()}catch(e){stop();setStatus(e instanceof Error?e.message:'Camera unavailable');setActive(false)}
       }
      }
      void tick()
      return
     }catch{if(cancelled)return}
    }
    await fallback()
   }catch(e){stop();if(!cancelled){setStatus(e instanceof Error?e.message:'Camera unavailable');setActive(false)}}
  }
  setStatus('Starting camera…');void start()
  return ()=>{cancelled=true;stop()}
 },[active,disabled,once])
 useEffect(()=>{if(disabled)setActive(false)},[disabled])
 return <div className="camera-barcode"><button type="button" className="btn" disabled={disabled} aria-pressed={active} onClick={()=>{setActive(v=>!v);setStatus('')}}><ScanBarcode size={17}/>{active?'Stop camera':'Scan with camera'}</button><small role="status">{status|| (active?'Camera scanning':'Camera off')}</small></div>
}
