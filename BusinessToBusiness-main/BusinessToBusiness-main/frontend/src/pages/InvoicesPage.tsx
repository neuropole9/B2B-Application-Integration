import {useEffect,useState} from 'react'
import {useNavigate,useParams} from 'react-router-dom'
import {Download,Eye,ReceiptText} from 'lucide-react'
import {api,downloadInvoice} from '../api/client'
import type {Invoice} from '../types'
import {Button,Card,Empty,Notice,PageTitle,Status,money} from '../components/UI'
import {useAuth} from '../app/AuthContext'

export default function InvoicesPage(){
  const {workspace='lighting'}=useParams()
  const {user}=useAuth()
  const nav=useNavigate()
  const [rows,setRows]=useState<Invoice[]>([])
  const [notice,setNotice]=useState<{kind:'error'|'success';text:string}>()
  const [busy,setBusy]=useState<string>()
  useEffect(()=>{api<Invoice[]>(`/api/v1/invoices?workspace=${workspace.toUpperCase()}`).then(setRows)},[workspace])
  const download=async(invoice:Invoice)=>{
    setBusy(invoice.id)
    setNotice(undefined)
    try{
      await downloadInvoice(invoice.id,invoice.number)
      setNotice({kind:'success',text:`Invoice ${invoice.number} is downloading.`})
    }catch(error:any){
      setNotice({kind:'error',text:error.message})
    }finally{
      setBusy(undefined)
    }
  }
  return <>
    <PageTitle title="Invoices" subtitle="Tax invoices generated from customer orders" badge={(user?.role==='ADMIN'||user?.role==='SUPER_ADMIN')?'Admin':'User'}/>
    {notice&&<Notice kind={notice.kind}>{notice.text}</Notice>}
    <Card className="table-card data-surface">
      <div className="section-head"><div><h2><ReceiptText size={20}/> Invoice Register</h2><p>Review issued invoices, due dates and payment status.</p></div><span className="record-count">{rows.length} records</span></div>
      {!rows.length?<Empty text="No invoices have been generated."/>:<div className="table-wrap"><table><thead><tr><th>Invoice No.</th><th>Customer</th><th>Order</th><th>Date</th><th>Due Date</th><th>Status</th><th>Grand Total</th><th>Actions</th></tr></thead><tbody>{rows.map(i=><tr key={i.id}><td className="linkish">{i.number}</td><td><b>{i.customer.company_name}</b></td><td>{i.order_number}</td><td>{i.invoice_date}</td><td>{i.due_date||'—'}</td><td><Status value={i.status}/></td><td className="amount-cell">{money(i.grand_total)}</td><td><div className="button-row"><Button variant="secondary" onClick={()=>nav(`/app/${workspace}/invoices/${i.id}`)}><Eye size={16}/> View</Button><Button variant="secondary" disabled={busy===i.id} onClick={()=>download(i)}><Download size={16}/> Download</Button></div></td></tr>)}</tbody></table></div>}
    </Card>
  </>
}
