import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Search, Download, Eye, Pencil, Trash2, Copy } from 'lucide-react'
import api, { getApiError } from '../api'

export default function SavedInvoices(){
  const [items,setItems]=useState([]); const [search,setSearch]=useState('')
  const [status,setStatus]=useState(''); const [from,setFrom]=useState(''); const [to,setTo]=useState('')
  const [error,setError]=useState('')
  const [viewingId,setViewingId]=useState(null)
  const load=()=>api.get('/invoices',{params:{search,status:status==='draft'?'draft':'',payment_status:status==='paid'||status==='unpaid'?status:'',from_date:from,to_date:to}})
    .then(r=>{setItems(r.data);setError('')}).catch(e=>{setError(getApiError(e,'Unable to load invoices'));setItems([])})
  useEffect(()=>{load()},[])
  const remove=async id=>{if(confirm('Delete this invoice?')){try{await api.delete(`/invoices/${id}`);load()}catch(e){setError(getApiError(e,'Could not delete invoice'))}}}
  const duplicate=async id=>{try{await api.post(`/invoices/${id}/duplicate`);load()}catch(e){setError(getApiError(e,'Could not duplicate invoice'))}}
  const viewPdf=async id=>{
    const previewWindow=window.open('about:blank','_blank')
    if(!previewWindow){setError('Allow pop-ups to view the invoice PDF.');return}
    setViewingId(id);setError('')
    let url
    try{
      const response=await api.get(`/invoices/${id}/pdf`,{responseType:'blob'})
      url=window.URL.createObjectURL(response.data)
      previewWindow.location.href=url
      const cleanup=window.setInterval(()=>{
        if(previewWindow.closed){
          window.URL.revokeObjectURL(url)
          window.clearInterval(cleanup)
        }
      },1000)
      window.setTimeout(()=>{
        window.clearInterval(cleanup)
        window.URL.revokeObjectURL(url)
      },600000)
    }catch(e){
      previewWindow.close()
      if(url)window.URL.revokeObjectURL(url)
      setError(getApiError(e,'Could not view invoice PDF'))
    }finally{setViewingId(null)}
  }
  const pdf=async id=>{
    try{
      const response=await api.get(`/invoices/${id}/pdf`,{responseType:"blob"})
      const url=window.URL.createObjectURL(response.data)
      const link=document.createElement("a")
      link.href=url
      link.download=`invoice-${id}.pdf`
      link.click()
      window.URL.revokeObjectURL(url)
    }catch(e){setError(getApiError(e,'Could not download invoice PDF'))}
  }
  return <>
    <div className="page-heading"><div><p className="eyebrow">Records</p><h1>Saved invoices</h1></div></div>
    {error&&<div className="error-state" role="alert">{error}</div>}
    <section className="panel">
      <div className="filters"><div className="search-box"><Search size={16}/><input value={search} onChange={e=>{setSearch(e.target.value)}} onKeyUp={load} placeholder="Search invoice or customer"/></div>
        <select value={status} onChange={e=>{setStatus(e.target.value)}}><option value="">All statuses</option><option value="paid">Paid</option><option value="unpaid">Unpaid</option><option value="draft">Draft</option></select>
        <input type="date" value={from} onChange={e=>setFrom(e.target.value)} aria-label="From date"/>
        <input type="date" value={to} onChange={e=>setTo(e.target.value)} aria-label="To date"/>
        <button className="button" onClick={load}>Filter</button>
      </div>
      <table><thead><tr><th>Invoice</th><th>Customer</th><th>Invoice date</th><th>Due date</th><th>Total</th><th>Status</th><th>Actions</th></tr></thead>
      <tbody>{items.map(i=><tr key={i.id}><td><b>{i.invoice_number}</b></td><td>{i.customer_name}</td><td>{i.invoice_date}</td><td>{i.due_date}</td><td>₹{Number(i.grand_total).toLocaleString('en-IN')}</td><td><span className={`status ${i.payment_status}`}>{i.payment_status}</span></td>
        <td><div className="row-actions"><Link className="icon-button" title="Edit" to={`/edit/${i.id}`}><Pencil size={15}/></Link><button className="icon-button" title="View Invoice" aria-label="View Invoice" disabled={viewingId===i.id} onClick={()=>viewPdf(i.id)}><Eye size={15}/></button><button className="icon-button" title="Download PDF" onClick={()=>pdf(i.id)}><Download size={15}/></button><button className="icon-button" title="Duplicate" onClick={()=>duplicate(i.id)}><Copy size={15}/></button><button className="icon-button danger" title="Delete" onClick={()=>remove(i.id)}><Trash2 size={15}/></button></div></td></tr>)}</tbody></table>
      {!items.length&&<div className="empty-state">No saved invoices found</div>}
    </section>
  </>
}
