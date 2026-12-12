import { useEffect, useState } from 'react'
import { Plus, Search, Pencil, Trash2 } from 'lucide-react'
import api, { getApiError } from '../api'

const blank={name:'',description:'',sku:'',hsn_sac:'',unit:'Nos',price:'',gst_rate:'5',stock_quantity:'0'}
export default function Products(){
  const [items,setItems]=useState([]); const [search,setSearch]=useState('')
  const [form,setForm]=useState(blank); const [editing,setEditing]=useState(null)
  const [error,setError]=useState('')
  const load=(q='')=>api.get('/products',{params:{search:q}}).then(r=>{setItems(r.data);setError('')}).catch(e=>{setError(getApiError(e,'Unable to load products'));setItems([])})
  useEffect(()=>{load()},[])
  const submit=async e=>{e.preventDefault();setError('')
    try{const payload={...form,price:Number(form.price),gst_rate:Number(form.gst_rate),stock_quantity:Number(form.stock_quantity)}
      if(editing) await api.put(`/products/${editing}`,payload); else await api.post('/products',payload)
      setForm(blank);setEditing(null);load(search)
    }catch(e){setError(getApiError(e,'Could not save product'))}
  }
  const remove=async id=>{if(!confirm('Delete this product?'))return;try{await api.delete(`/products/${id}`);load(search)}catch(e){setError(getApiError(e,'Could not delete product'))}}
  return <>
    <div className="page-heading"><div><p className="eyebrow">Catalog</p><h1>Products</h1></div></div>
    {error&&<div className="error-state">{error}</div>}
    <div className="split-layout">
      <section className="panel"><div className="search-box"><Search size={16}/><input value={search} onChange={e=>{setSearch(e.target.value);load(e.target.value)}} placeholder="Search products"/></div>
        <table><thead><tr><th>Product</th><th>SKU</th><th>Unit</th><th>Price</th><th>GST</th><th></th></tr></thead>
        <tbody>{items.map(p=><tr key={p.id}><td><b>{p.name}</b><small>{p.description}</small></td><td>{p.sku||'-'}</td><td>{p.unit}</td><td>₹{Number(p.price).toLocaleString('en-IN')}</td><td>{p.gst_rate}%</td>
          <td><button className="icon-button" title="Edit" onClick={()=>{setEditing(p.id);setForm({...p})}}><Pencil size={15}/></button><button className="icon-button danger" title="Delete" onClick={()=>remove(p.id)}><Trash2 size={15}/></button></td></tr>)}</tbody></table>
        {!items.length&&<div className="empty-state">No products found</div>}
      </section>
      <section className="panel form-panel"><h2>{editing?'Edit product':'Add product'}</h2>
        <form onSubmit={submit}>
          {[
            ['name','Product name','text'],['description','Description','text'],['sku','SKU','text'],
            ['hsn_sac','HSN/SAC','text'],['unit','Unit','text'],['price','Price','number'],
            ['gst_rate','GST rate (%)','number'],['stock_quantity','Stock quantity','number']
          ].map(([key,label,type])=><label key={key}>{label}<input type={type} required={key==='name'||key==='price'} value={form[key]} onChange={e=>setForm({...form,[key]:e.target.value})}/></label>)}
          <button className="button primary" type="submit"><Plus size={16}/>{editing?'Save changes':'Add product'}</button>
        </form>
      </section>
    </div>
  </>
}
