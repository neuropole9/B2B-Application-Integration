import {useEffect,useState} from 'react'
import {Navigate,useParams,useSearchParams} from 'react-router-dom'
import {api} from '../api/client'
import {Notice} from '../components/UI'
import type {Model} from '../features/catalogue/types'
import ProductModelPage from './ProductModelPage'

// Existing model bookmarks open the restored product editor. The model tools
// remain explicitly available without changing any model or SKU identities.
export default function ProductModelRoute(){
  const {workspace='lighting',id=''}=useParams()
  const [search]=useSearchParams()
  const advanced=search.get('advanced')==='1'
  const [result,setResult]=useState<{id:string;model:Model}>()
  const [error,setError]=useState('')
  useEffect(()=>{
    if(advanced)return
    let live=true
    setError('')
    api<Model>(`/api/v1/product-models/${id}`).then(model=>{
      if(live)setResult({id,model})
    }).catch(e=>{if(live)setError(e.message)})
    return()=>{live=false}
  },[id,advanced])
  if(advanced)return <ProductModelPage/>
  if(error)return <Notice kind="error">{error}</Notice>
  if(!result||result.id!==id)return <p>Loading product…</p>
  const sku=result.model.variants[0]?.id
  const query=sku?`?${new URLSearchParams({model:sku})}`:''
  return <Navigate replace to={`/app/${workspace}/products/${result.model.family_id}${query}`}/>
}
