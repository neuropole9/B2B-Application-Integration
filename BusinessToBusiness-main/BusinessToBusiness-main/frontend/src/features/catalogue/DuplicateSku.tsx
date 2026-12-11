import {useState} from 'react'
import {post} from '../../api/client'
import {Button,Modal,Notice} from '../../components/UI'
import {AttributeFields} from './AttributeFields'
import type {Model} from './types'
import type {Product} from '../../types'

export default function DuplicateSku({model,product,onClose,onSaved}:{model:Model;product:Product;onClose:()=>void;onSaved:()=>void}){
  const [sku,setSku]=useState(''),[values,setValues]=useState(product.variant_specs||product.specs),[price,setPrice]=useState(false),[busy,setBusy]=useState(false),[error,setError]=useState('')
  const save=async()=>{setBusy(true);setError('');try{await post(`/api/v1/product-variants/${product.id}/duplicate`,{sku,specs:values,copy_pricing:price});onSaved();onClose()}catch(e:any){setError(e.message)}finally{setBusy(false)}}
  return <Modal open title={`Duplicate ${product.sku}`} onClose={onClose} footer={<><Button variant="secondary" disabled={busy} onClick={onClose}>Cancel</Button><Button disabled={busy||!sku.trim()} onClick={save}>Create draft SKU</Button></>}>
    {error&&<Notice kind="error">{error}</Notice>}<p>Choose a new SKU and a new variation combination. The new SKU inherits this model’s shared specifications.</p>
    <label>New SKU<input value={sku} onChange={e=>setSku(e.target.value)}/></label>
    <AttributeFields attributes={model.attributes.filter(a=>model.variation_axes.includes(a.spec_key)||a.spec_key in values)} values={values} onChange={(key,value)=>setValues(v=>({...v,[key]:value}))}/>
    <label><input type="checkbox" checked={price} onChange={e=>setPrice(e.target.checked)}/> Explicitly copy base price</label>
  </Modal>
}
