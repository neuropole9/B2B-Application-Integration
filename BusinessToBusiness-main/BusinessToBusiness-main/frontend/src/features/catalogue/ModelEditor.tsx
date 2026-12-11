import {useState} from 'react'
import {patch} from '../../api/client'
import {Button,Notice} from '../../components/UI'
import type {Model} from './types'
export default function ModelEditor({model,onSaved}:{model:Model;onSaved:()=>Promise<unknown>}){
  const [form,setForm]=useState({name:model.name,model_number:model.model_number,brand:model.brand,manufacturer:model.manufacturer||'',description:model.description||'',short_description:model.short_description||'',warranty:model.warranty||'',lead_time_days:model.lead_time_days==null?'':String(model.lead_time_days),tax_rate:String(model.tax_rate??18),minimum_order_quantity:String(model.minimum_order_quantity??1)})
  const [error,setError]=useState(''),[busy,setBusy]=useState(false)
  const save=async()=>{setBusy(true);setError('');try{await patch(`/api/v1/product-models/${model.id}`,{...form,manufacturer:form.manufacturer||null,warranty:form.warranty||null,lead_time_days:form.lead_time_days.trim()?Number(form.lead_time_days):null});await onSaved()}catch(e:any){setError(e.message)}finally{setBusy(false)}}
  return <details className="attribute-group"><summary>Edit shared model information</summary>{error&&<Notice kind="error">{error}</Notice>}<div className="pim-form-grid">{(Object.keys(form) as (keyof typeof form)[]).map(key=><label key={key}>{key.replaceAll('_',' ')}{key==='description'||key==='short_description'?<textarea value={form[key]} onChange={e=>setForm(f=>({...f,[key]:e.target.value}))}/>:<input value={form[key]} onChange={e=>setForm(f=>({...f,[key]:e.target.value}))}/>}</label>)}</div><Button disabled={busy} onClick={save}>Save shared information</Button></details>
}
