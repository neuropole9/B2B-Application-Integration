import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { FileText, IndianRupee, BadgeCheck, CircleAlert } from 'lucide-react'
import { getApiError, getDashboardStats, parseDashboardStats } from '../api'

export default function Dashboard(){
  const [data,setData]=useState(null)
  const [error,setError]=useState('')
  const [attempt,setAttempt]=useState(0)
  useEffect(()=>{
    let active=true
    setError('')
    getDashboardStats()
      .then(r=>{
        const stats=parseDashboardStats(r.data)
        if(active)setData(stats)
      })
      .catch(e=>{if(active)setError(getApiError(e,'Unable to load dashboard'))})
    return ()=>{active=false}
  },[attempt])
  if(error) return <div className="error-state" role="alert">{error}<div className="actions"><button className="button primary" onClick={()=>setAttempt(value=>value+1)}>Retry</button></div></div>
  if(!data) return <div className="loading">Loading dashboard...</div>
  const cards=[
    ['Total invoices',data.total_invoices,FileText],
    ['Total value',`₹${Number(data.total_value).toLocaleString('en-IN')}`,IndianRupee],
    ['Paid invoices',data.paid_invoices,BadgeCheck],
    ['Unpaid invoices',data.unpaid_invoices,CircleAlert],
  ]
  return <>
    <div className="page-heading"><div><p className="eyebrow">Overview</p><h1>Dashboard</h1></div>
      <Link to="/create" className="button primary">Create New Invoice</Link></div>
    <div className="stats-grid">{cards.map(([label,value,Icon])=>(
      <div className="stat-card" key={label}><div className="stat-icon"><Icon size={20}/></div>
        <div><span>{label}</span><strong>{value}</strong></div></div>
    ))}</div>
    <section className="panel"><div className="panel-head"><h2>Recent invoices</h2><Link to="/invoices">View all</Link></div>
      {data.recent_invoices.length ? <table><thead><tr><th>Invoice</th><th>Customer</th><th>Date</th><th>Status</th><th>Total</th></tr></thead>
      <tbody>{data.recent_invoices.map(i=><tr key={i.id}><td><Link to={`/edit/${i.id}`}>{i.invoice_number}</Link></td><td>{i.customer_name}</td><td>{i.invoice_date}</td><td><span className={`status ${i.payment_status}`}>{i.payment_status}</span></td><td>₹{Number(i.grand_total).toLocaleString('en-IN')}</td></tr>)}</tbody></table>
      : <div className="empty-state">No invoices yet</div>}
    </section>
  </>
}
