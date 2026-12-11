import {useState} from 'react'
import {post} from '../../api/client'
import {Button,Notice} from '../../components/UI'
import type {Attribute} from './types'
import {AttributeFields} from './AttributeFields'

export default function BindingEditor({family,attribute,onSaved}:{family:string;attribute:Attribute;onSaved:()=>void}){
  const [a,setA]=useState(attribute),[value,setValue]=useState<unknown>((attribute.default_value as {value?:unknown})?.value??attribute.default_value),[error,setError]=useState(''),[busy,setBusy]=useState(false)
  const flags=['required','variation_axis','filterable','comparable','show_in_catalogue','show_in_quotation_pdf','show_in_project_book','show_in_technical_pdf'] as const
  const save=async()=>{setBusy(true);setError('');try{await post(`/api/v1/product-families/${family}/attributes`,{attribute_id:a.attribute_id,sort_order:a.sort_order,default_value:value??null,allowed_options:a.allowed_values,...Object.fromEntries(flags.map(k=>[k,a[k]]))});onSaved()}catch(e:any){setError(e.message)}finally{setBusy(false)}}
  return <details><summary>{a.group_name} · {a.label} · {a.data_type}</summary>{error&&<Notice kind="error">{error}</Notice>}<div className="pim-form-grid">{flags.map(k=><label key={k}><input type="checkbox" checked={!!a[k]} onChange={e=>setA(v=>({...v,[k]:e.target.checked}))}/>{k.replaceAll('_',' ')}</label>)}<label>Display order<input type="number" value={a.sort_order} onChange={e=>setA(v=>({...v,sort_order:Number(e.target.value)}))}/></label>{['single_select','multi_select'].includes(a.data_type)&&<label>Family options (comma separated)<input value={a.allowed_values.join(', ')} onChange={e=>setA(v=>({...v,allowed_values:e.target.value.split(',').map(x=>x.trim()).filter(Boolean)}))}/></label>}</div><p>Family default</p><AttributeFields attributes={[{...a,required:false}]} values={{[a.spec_key]:value}} onChange={(_,v)=>setValue(v)}/><Button disabled={busy} onClick={save}>Save family binding</Button></details>
}
