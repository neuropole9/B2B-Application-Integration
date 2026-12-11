import {useEffect,useState,type ImgHTMLAttributes} from 'react'
import {raw} from '../api/client'

type Entry={refs:number;promise:Promise<string>;url?:string;generation:number}
const pending=new Map<string,Entry>()
let generation=0
function clear(){
  generation++
  for(const entry of pending.values())if(entry.url)URL.revokeObjectURL(entry.url)
  pending.clear()
}
if(typeof window!=='undefined')window.addEventListener('protected-state-cleared',clear)
function acquire(source:string){
  let entry=pending.get(source)
  if(!entry){
    const created:Entry={refs:0,generation,promise:Promise.resolve('')}
    created.promise=raw(source).then(async response=>{
      if(!response.ok)throw new Error('Image unavailable')
      const blob=await response.blob()
      if(created.generation!==generation||created.refs===0)throw new Error('Image access changed')
      created.url=URL.createObjectURL(blob);return created.url
    })
    pending.set(source,created);entry=created
  }
  entry.refs++
  return entry
}
function release(source:string,entry:Entry){
  entry.refs--
  if(entry.refs===0){if(entry.url)URL.revokeObjectURL(entry.url);if(pending.get(source)===entry)pending.delete(source)}
}
export function AuthenticatedImage({src='',alt='',onError,...props}:ImgHTMLAttributes<HTMLImageElement>){
  const protectedSource=src.startsWith('/api/v1/')
  const [state,setState]=useState<{source:string;url?:string;failed?:boolean}>({source:src})
  const [epoch,setEpoch]=useState(generation)
  useEffect(()=>{const reset=(event:Event)=>{const refetch=(event as CustomEvent)?.detail?.refetch!==false;setState({source:src,failed:!refetch});setEpoch(refetch?generation:-1)};window.addEventListener('protected-state-cleared',reset);return()=>window.removeEventListener('protected-state-cleared',reset)},[src])
  useEffect(()=>{
    if(!protectedSource||epoch===-1)return
    let live=true
    setState({source:src})
    const entry=acquire(src)
    entry.promise.then(url=>{if(live)setState({source:src,url})}).catch(()=>{if(live)setState({source:src,failed:true})})
    return()=>{live=false;release(src,entry)}
  },[src,protectedSource,epoch])
  if(protectedSource&&(state.source!==src||!state.url))return <span className="product-image-unavailable" role="img" aria-label={state.failed?`Image unavailable: ${alt}`:`Loading image: ${alt}`}>{state.failed?'Image unavailable':'Loading image…'}</span>
  return <img {...props} src={protectedSource?state.url:src} alt={alt} onError={onError}/>
}
