import {memo} from 'react'
import type {Attribute} from './types'
type Props={attribute:Attribute;value:unknown;onChange:(key:string,value:unknown)=>void}
export const AttributeField=memo(function AttributeField({attribute:a,value,onChange}:Props){
  const change=(v:unknown)=>onChange(a.spec_key,v)
  const id=`attribute-${a.id}`
  let input
  if(a.data_type==='boolean')input=<select id={id} value={value==null?'':String(value)} onChange={e=>change(e.target.value===''?null:e.target.value==='true')}><option value="">Choose…</option><option value="true">Yes</option><option value="false">No</option></select>
  else if(a.data_type==='single_select')input=<select id={id} value={String(value??'')} onChange={e=>change(e.target.value)}><option value="">Choose…</option>{a.allowed_values.map(v=><option key={v}>{v}</option>)}</select>
  else if(a.data_type==='multi_select')input=<select id={id} multiple value={Array.isArray(value)?value:[]} onChange={e=>change(Array.from(e.target.selectedOptions,o=>o.value))}>{a.allowed_values.map(v=><option key={v}>{v}</option>)}</select>
  else if(a.data_type==='measurement'){
    const v=(value&&typeof value==='object'?value:{}) as {amount?:string;unit?:string}
    input=<div className="measurement-input"><input id={id} inputMode="decimal" value={v.amount??''} onChange={e=>change({amount:e.target.value,unit:v.unit||a.unit})}/><select aria-label={`${a.label} unit`} value={v.unit||a.unit||''} onChange={e=>change({...v,unit:e.target.value})}>{(a.allowed_units.length?a.allowed_units:[a.unit||'']).map(u=><option key={u}>{u}</option>)}</select></div>
  }else if(a.data_type==='long_text')input=<textarea id={id} value={String(value??'')} onChange={e=>change(e.target.value)}/>
  else input=<input id={id} type={a.data_type==='date'?'date':'text'} inputMode={['number','integer','decimal'].includes(a.data_type)?'decimal':undefined} value={String(value??'')} onChange={e=>change(e.target.value)}/>
  return <label className="attribute-field" htmlFor={id}><span>{a.label}{a.required?' *':''}{a.unit&&a.data_type!=='measurement'?` (${a.unit})`:''}</span>{input}</label>
})
export function AttributeFields({attributes,values,onChange}:{attributes:Attribute[];values:Record<string,unknown>;onChange:Props['onChange']}){
  const groups=Array.from(new Set(attributes.map(x=>x.group_name||'GENERAL')))
  return <>{groups.map(group=><fieldset key={group} className="attribute-group"><legend>{group.replaceAll('_',' ')}</legend><div className="pim-form-grid">{attributes.filter(a=>(a.group_name||'GENERAL')===group).map(a=><AttributeField key={a.id} attribute={a} value={values[a.spec_key]} onChange={onChange}/>)}</div></fieldset>)}</>
}
