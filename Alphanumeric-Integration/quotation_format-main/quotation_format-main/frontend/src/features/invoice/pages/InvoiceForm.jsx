import { useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { ArrowDown, ArrowUp, Plus, Trash2, Save, Download } from 'lucide-react'
import api, { getApiError } from '../api'

const today=()=>new Date().toISOString().slice(0,10)
const blankItem={description:'',hsn_sac:'',unit:'Nos',quantity:1,unit_price:0,discount:0,gst_rate:18}
const defaultDeclarations=[
  {id:'default-1',text:'Goods once sold will not be taken back or exchanged.',selected:true},
  {id:'default-2',text:'Risk and responsibility cease once goods are dispatched.',selected:true},
  {id:'default-3',text:'Delay in payment will be charged at 24% after 7 days.',selected:true},
]
const defaultDeclarationIds=new Set(defaultDeclarations.map(item=>item.id))
const companyDefaultFields={
  company_name:'name',
  company_address:'address',
  company_gstin:'gstin',
  company_state:'state',
  company_state_code:'state_code',
  company_phone:'phone',
  company_email:'email',
  bank_account_holder:'account_holder',
  bank_name:'bank_name',
  bank_account_number:'account_number',
  bank_branch:'branch',
  bank_ifsc:'ifsc',
}
const DEFAULT_COMPANY_PROFILE={
  company_name:'ALPHANUMERIC INNOVATIONS PRIVATE LIMITED',
  company_address:'5th Floor, East Avenue, Ayyappa Society, Madhapur, Hyderabad, Telangana - 500081',
  company_gstin:'36BFOPP6019J2ZX',
  company_state:'Telangana',
  company_state_code:'36',
  company_phone:'9000046469',
  company_email:'alphanumericinnovations@gmail.com',
}
const billingToShippingFields=[
  ['customer_name','consignee_name'],
  ['customer_address','consignee_address'],
  ['customer_gstin','consignee_gstin'],
  ['customer_state','consignee_state'],
  ['customer_state_code','consignee_state_code'],
  ['customer_phone','consignee_phone'],
  ['customer_email','consignee_email'],
]

const defaultsToForm=defaults=>({
  ...DEFAULT_COMPANY_PROFILE,
  bank_account_holder:defaults?.account_holder??'',
  bank_name:defaults?.bank_name??'',
  bank_account_number:defaults?.account_number??'',
  bank_branch:defaults?.branch??'',
  bank_ifsc:defaults?.ifsc??'',
})
const blankForm=()=>({
  customer_name:'',customer_address:'',customer_phone:'',customer_email:'',customer_gstin:'',
  customer_state:'Telangana',customer_state_code:'36',
  consignee_name:'',consignee_address:'',consignee_phone:'',consignee_email:'',consignee_gstin:'',
  consignee_state:'',consignee_state_code:'',same_as_billing:true,
  ...DEFAULT_COMPANY_PROFILE,
  bank_account_holder:'',bank_name:'',bank_account_number:'',bank_branch:'',bank_ifsc:'',
  invoice_date:today(),due_date:today(),place_of_supply:'Telangana',place_state_code:'36',
  payment_terms:'Due within 7 days',
  delivery_note:'',reference_no:'',reference_date:'',other_references:'',
  buyers_order_no:'',buyers_order_date:'',dispatch_document_no:'',delivery_note_date:'',
  dispatched_through:'',destination:'',terms_of_delivery:'',
  payment_status:'unpaid',status:'draft',notes:'',signature_image:'default',declarations:defaultDeclarations.map(item=>({...item})),
  items:[{...blankItem}],
})
const shippingValues=form=>Object.fromEntries(
  billingToShippingFields.map(([billing,shipping])=>[shipping,form[billing]??''])
)
const getDeclarations=value=>{
  const saved=Array.isArray(value)
    ? value.map((item,index)=>({
        id:item.id||`saved-${index+1}`,
        text:item.text??'',
        selected:Boolean(item.selected),
      }))
    : []
  const savedDefaults=new Map(saved.filter(item=>defaultDeclarationIds.has(item.id)).map(item=>[item.id,item]))
  const defaults=defaultDeclarations.map(item=>({
    ...item,
    selected:savedDefaults.has(item.id)?savedDefaults.get(item.id).selected:true,
  }))
  return [...defaults,...saved.filter(item=>!defaultDeclarationIds.has(item.id))]
}
const declarationId=()=>`custom-${Date.now()}-${Math.random().toString(36).slice(2,8)}`
const invoicePayload=(form,status=form.status)=>({...form,
  delivery_note:form.delivery_note||null,
  reference_no:form.reference_no||null,
  reference_date:form.reference_date||null,
  other_references:form.other_references||null,
  buyers_order_no:form.buyers_order_no||null,
  buyers_order_date:form.buyers_order_date||null,
  dispatch_document_no:form.dispatch_document_no||null,
  delivery_note_date:form.delivery_note_date||null,
  dispatched_through:form.dispatched_through||null,
  destination:form.destination||null,
  terms_of_delivery:form.terms_of_delivery||null,
  status,payment_status:form.payment_status,
  declarations:form.declarations.map(item=>({...item,text:item.text.trim()})),
  items:form.items.map(item=>({...item,product_id:item.product_id?Number(item.product_id):null,
    quantity:Number(item.quantity),unit_price:Number(item.unit_price),discount:Number(item.discount),gst_rate:Number(item.gst_rate)}))})
const validateInvoiceForPdf=form=>{
  if(!form.customer_name.trim())return 'Buyer / Company Name is required.'
  if(!form.customer_address.trim())return 'Billing Address is required.'
  if(!form.invoice_date||!form.due_date)return 'Invoice date and due date are required.'
  if(form.due_date<form.invoice_date)return 'Due date cannot be before invoice date.'
  if(!form.place_of_supply.trim()||!form.place_state_code.trim())return 'Place of supply and state code are required.'
  if(!form.items.length)return 'Add at least one invoice item.'
  for(const [index,item] of form.items.entries()){
    if(!item.description.trim())return `Description is required for item ${index+1}.`
    if(!Number.isFinite(Number(item.quantity))||Number(item.quantity)<=0)return `Enter a quantity greater than zero for item ${index+1}.`
    if(!Number.isFinite(Number(item.unit_price))||Number(item.unit_price)<0)return `Enter a valid unit price for item ${index+1}.`
    if(!Number.isFinite(Number(item.discount))||Number(item.discount)<0||Number(item.discount)>100)return `Enter a discount from 0 to 100 for item ${index+1}.`
    if(!Number.isFinite(Number(item.gst_rate))||Number(item.gst_rate)<0||Number(item.gst_rate)>100)return `Enter a GST rate from 0 to 100 for item ${index+1}.`
  }
  if(form.declarations.some(item=>!item.text.trim()))return 'Fill in or delete declarations with empty text before downloading.'
  return ''
}
const invoicePdfFilename=value=>{
  const name=String(value||'invoice').replace(/\.pdf$/i,'').replace(/[<>:"/\\|?*\u0000-\u001f]/g,'-').trim().replace(/[. ]+$/,'')
  return `${name||'invoice'}.pdf`
}
const blobToDataUrl=blob=>new Promise((resolve,reject)=>{
  const reader=new FileReader()
  reader.onload=()=>typeof reader.result==='string'?resolve(reader.result):reject(new Error('Unable to read the selected signature image.'))
  reader.onerror=()=>reject(new Error('Unable to read the selected signature image.'))
  reader.readAsDataURL(blob)
})
const validateSignatureFile=async file=>{
  if(!['image/png','image/jpeg'].includes(file.type))throw new Error('Upload a PNG or JPEG signature image.')
  if(file.size>2*1024*1024)throw new Error('Signature image must be no larger than 2 MB.')
  const dataUrl=await blobToDataUrl(file)
  await new Promise((resolve,reject)=>{
    const image=new Image()
    image.onload=()=>{
      if(image.naturalWidth*image.naturalHeight>25000000)reject(new Error('Signature image dimensions are too large.'))
      else resolve()
    }
    image.onerror=()=>reject(new Error('Invalid signature image.'))
    image.src=dataUrl
  })
  return dataUrl
}

function DeclarationsEditor({declarations,onChange}){
  const [customText,setCustomText]=useState('')
  const update=(index,changes)=>onChange(items=>items.map((item,itemIndex)=>
    itemIndex===index?{...item,...changes}:item
  ))
  const move=(index,offset)=>onChange(items=>{
    const customIndexes=items.map((item,itemIndex)=>defaultDeclarationIds.has(item.id)?-1:itemIndex).filter(itemIndex=>itemIndex>=0)
    const position=customIndexes.indexOf(index)
    const targetPosition=position+offset
    if(position<0||targetPosition<0||targetPosition>=customIndexes.length)return items
    const reordered=[...items]
    const target=customIndexes[targetPosition]
    ;[reordered[index],reordered[target]]=[reordered[target],reordered[index]]
    return reordered
  })
  const add=()=>{
    const text=customText.trim()
    if(!text)return
    onChange(items=>[...items,{id:declarationId(),text,selected:true}])
    setCustomText('')
  }
  const selectAll=()=>onChange(items=>items.map(item=>({...item,selected:true})))
  const clearAll=()=>onChange(items=>items.map(item=>({...item,selected:false})))
  const restoreDefaults=()=>onChange(items=>[
    ...defaultDeclarations.map(item=>({...item})),
    ...items.filter(item=>!defaultDeclarationIds.has(item.id)),
  ])

  return <section className="panel invoice-declarations">
    <div className="panel-head">
      <h2>Declarations</h2>
      <div className="invoice-declaration-actions">
        <button type="button" className="button" onClick={selectAll}>Select all</button>
        <button type="button" className="button" onClick={clearAll}>Clear all</button>
        <button type="button" className="button" onClick={restoreDefaults}>Restore defaults</button>
      </div>
    </div>
    <div className="invoice-declaration-list">
      {declarations.map((item,index)=>{
        const isDefault=defaultDeclarationIds.has(item.id)
        return <div className="invoice-declaration-item" key={item.id}>
        <input
          type="checkbox"
          checked={item.selected}
          aria-label={`Select declaration ${index+1}`}
          onChange={event=>update(index,{selected:event.target.checked})}
        />
        {isDefault
          ? <div className="invoice-declaration-static">{item.text}</div>
          : <textarea
              value={item.text}
              aria-label={`Custom declaration ${index+1} text`}
              onChange={event=>update(index,{text:event.target.value})}
            />}
        {!isDefault&&<div className="invoice-declaration-row-actions">
          <button type="button" className="icon-button" disabled={index===declarations.findIndex(declaration=>!defaultDeclarationIds.has(declaration.id))} aria-label="Move declaration up" onClick={()=>move(index,-1)}><ArrowUp size={16}/></button>
          <button type="button" className="icon-button" disabled={index===declarations.map((declaration,itemIndex)=>defaultDeclarationIds.has(declaration.id)?-1:itemIndex).filter(itemIndex=>itemIndex>=0).slice(-1)[0]} aria-label="Move declaration down" onClick={()=>move(index,1)}><ArrowDown size={16}/></button>
          <button type="button" className="icon-button danger" aria-label="Delete declaration" onClick={()=>onChange(items=>items.filter((_,itemIndex)=>itemIndex!==index))}><Trash2 size={16}/></button>
        </div>}
      </div>
      })}
      {!declarations.length&&<p className="empty-state">No declarations. Add one below or restore defaults.</p>}
    </div>
    <div className="invoice-add-declaration">
      <label htmlFor="invoice-custom-declaration">Add custom declaration</label>
      <div>
        <textarea id="invoice-custom-declaration" placeholder="Enter custom declaration" value={customText} onChange={event=>setCustomText(event.target.value)} />
        <button type="button" className="button primary" disabled={!customText.trim()} onClick={add}><Plus size={16}/>Add Declaration</button>
      </div>
    </div>
  </section>
}

export default function InvoiceForm(){
  const {id}=useParams(); const navigate=useNavigate()
  const [form,setForm]=useState(blankForm)
  const [error,setError]=useState(''); const [saving,setSaving]=useState(false)
  const [downloading,setDownloading]=useState(false)
  const [loading,setLoading]=useState(true)
  const [signatureBusy,setSignatureBusy]=useState(false)
  const [defaultSignaturePreview,setDefaultSignaturePreview]=useState('')
  useEffect(()=>{
    let active=true
    let previewUrl=''
    api.get('/signature/default',{responseType:'blob'})
      .then(response=>{
        previewUrl=window.URL.createObjectURL(response.data)
        if(active)setDefaultSignaturePreview(previewUrl)
        else window.URL.revokeObjectURL(previewUrl)
      })
      .catch(e=>{if(active)setError(getApiError(e,'Unable to load the default signature'))})
    return ()=>{
      active=false
      if(previewUrl)window.URL.revokeObjectURL(previewUrl)
    }
  },[])
  useEffect(()=>{
    let active=true
    setLoading(true);setError('')
    const requests=[api.get('/company')]
    if(id)requests.push(api.get(`/invoices/${id}`))
    Promise.all(requests)
      .then(async ([companyResponse,invoiceResponse])=>{
        if(!active)return
        const defaults=defaultsToForm(companyResponse.data)
        if(invoiceResponse){
          const invoice=invoiceResponse.data
          let signatureImage=invoice.signature_path==='default'?'default':null
          if(invoice.signature_path?.startsWith('custom:')){
            const signatureResponse=await api.get(`/invoices/${id}/signature`,{responseType:'blob'})
            signatureImage=await blobToDataUrl(signatureResponse.data)
          }
          if(!active)return
          const sameAsBilling=invoice.same_as_billing??true
          const buyerValues={
            customer_name:invoice.customer_name??'',
            customer_address:invoice.customer_address??'',
            customer_phone:invoice.customer_phone??'',
            customer_email:invoice.customer_email??'',
            customer_gstin:invoice.customer_gstin??'',
            customer_state:invoice.customer_state??'',
            customer_state_code:invoice.customer_state_code??'',
          }
          const shipping=sameAsBilling
            ? shippingValues(buyerValues)
            : Object.fromEntries(billingToShippingFields.map(([,field])=>[field,invoice[field]??'']))
          const savedCompany=Object.fromEntries(
            Object.keys(companyDefaultFields).map(field=>[field,invoice[field]??defaults[field]??''])
          )
          setForm({
            ...blankForm(),
            ...invoice,
            signature_image:signatureImage,
            ...buyerValues,
            ...shipping,
            ...savedCompany,
            same_as_billing:sameAsBilling,
            declarations:getDeclarations(invoice.declarations),
            delivery_note:invoice.delivery_note||'',
            reference_no:invoice.reference_no||'',
            reference_date:invoice.reference_date||'',
            other_references:invoice.other_references||'',
            buyers_order_no:invoice.buyers_order_no||'',
            buyers_order_date:invoice.buyers_order_date||'',
            dispatch_document_no:invoice.dispatch_document_no||'',
            delivery_note_date:invoice.delivery_note_date||'',
            dispatched_through:invoice.dispatched_through||'',
            destination:invoice.destination||'',
            terms_of_delivery:invoice.terms_of_delivery||'',
            items:(invoice.items||[]).map(item=>({...item,product_id:item.product_id||''})),
          })
        }else{
          const initial={...blankForm(),...defaults}
          setForm({...initial,...shippingValues(initial)})
        }
      })
      .catch(e=>{if(active)setError(getApiError(e,'Unable to load invoice form'))})
      .finally(()=>{if(active)setLoading(false)})
    return ()=>{active=false}
  },[id])
  const setField=(key,value)=>setForm(current=>{
    const next={...current,[key]:value}
    if(current.same_as_billing){
      const shipping=billingToShippingFields.find(([billing])=>billing===key)?.[1]
      if(shipping)next[shipping]=value
    }
    return next
  })
  const uploadSignature=async event=>{
    const file=event.currentTarget.files?.[0]
    event.currentTarget.value=''
    if(!file)return
    setSignatureBusy(true);setError('')
    try{
      setField('signature_image',await validateSignatureFile(file))
    }catch(error){
      setError(error instanceof Error?error.message:'Unable to read the selected signature image.')
    }finally{setSignatureBusy(false)}
  }
  const setItem=(index,key,value)=>setForm(f=>({...f,items:f.items.map((i,n)=>n===index?{...i,[key]:value}:i)}))
  const setDeclarations=updater=>setForm(f=>({
    ...f,
    declarations:typeof updater==='function'?updater(f.declarations):updater,
  }))
  const setSameAsBilling=checked=>setForm(current=>{
    const next={...current,same_as_billing:checked}
    return checked?{...next,...shippingValues(current)}:next
  })
  const restoreCompanyDefaults=()=>setForm(current=>({
    ...current,
    ...DEFAULT_COMPANY_PROFILE,
  }))
  const totals=(()=>{
    let subtotal=0,cgst=0,sgst=0,igst=0
    const same=String(form.company_state_code||'').trim()===String(form.place_state_code||'').trim()
    form.items.forEach(item=>{
      const taxable=Number(item.quantity||0)*Number(item.unit_price||0)*(1-Number(item.discount||0)/100)
      subtotal+=taxable
      if(same){cgst+=taxable*Number(item.gst_rate||0)/200;sgst+=taxable*Number(item.gst_rate||0)/200}
      else igst+=taxable*Number(item.gst_rate||0)/100
    })
    return {subtotal,cgst,sgst,igst,total:subtotal+cgst+sgst+igst}
  })()
  const money=n=>Number(n).toLocaleString('en-IN',{minimumFractionDigits:2,maximumFractionDigits:2})
  const submit=async(status='draft')=>{
    if(form.declarations.some(item=>!item.text.trim())){
      setError('Fill in or delete declarations with empty text before saving.')
      return
    }
    setSaving(true);setError('')
    try{
      const payload=invoicePayload(form,status)
      if(id)await api.put(`/invoices/${id}`,payload);else await api.post('/invoices',payload)
      navigate('/invoices')
    }catch(e){setError(getApiError(e,'Could not save invoice'))}finally{setSaving(false)}
  }
  const downloadCurrentPdf=async()=>{
    const validationError=validateInvoiceForPdf(form)
    if(validationError){setError(validationError);return}
    setDownloading(true);setError('')
    try{
      const response=await api.post('/invoices/pdf-preview',invoicePayload(form),{responseType:'blob'})
      const url=window.URL.createObjectURL(response.data)
      const disposition=response.headers['content-disposition']||''
      const suggested=disposition.match(/filename="?([^";]+)"?/i)?.[1]
      const link=document.createElement('a')
      link.href=url
      link.download=invoicePdfFilename(form.invoice_number||suggested)
      document.body.appendChild(link)
      link.click()
      link.remove()
      window.setTimeout(()=>window.URL.revokeObjectURL(url),1000)
    }catch(e){setError(getApiError(e,'Could not generate invoice PDF'))}finally{setDownloading(false)}
  }
  if(loading)return <div className="loading">Loading invoice...</div>
  if(error&&!form.customer_name&&!id)return <div className="error-state" role="alert">{error}</div>
  return <>
    <div className="page-heading"><div><p className="eyebrow">{id?'Update':'New'}</p><h1>{id?'Edit invoice':'Create invoice'}</h1></div>
      <div className="actions">{!id&&<button type="button" className="button" onClick={downloadCurrentPdf} disabled={saving||downloading||signatureBusy}><Download size={16}/>{downloading?'Preparing PDF...':'Download PDF'}</button>}<button type="button" className="button" onClick={()=>submit('draft')} disabled={saving||downloading||signatureBusy}><Save size={16}/>Save draft</button>
      <button type="button" className="button primary" onClick={()=>submit('saved')} disabled={saving||downloading||signatureBusy}>Save invoice</button></div></div>
    {error&&<div className="error-state" role="alert">{error}</div>}
    <section className="panel form-grid">
      <div className="panel-head invoice-form-heading"><h2>Company Details</h2><button type="button" className="button" onClick={restoreCompanyDefaults}>Restore Defaults</button></div>
      <label>Company Name<input value={form.company_name} onChange={event=>setField('company_name',event.target.value)}/></label>
      <label className="full">Company Address<textarea value={form.company_address} onChange={event=>setField('company_address',event.target.value)}/></label>
      <label>GSTIN/UIN<input value={form.company_gstin} onChange={event=>setField('company_gstin',event.target.value)}/></label>
      <label>State Name<input value={form.company_state} onChange={event=>setField('company_state',event.target.value)}/></label>
      <label>State Code<input value={form.company_state_code} onChange={event=>setField('company_state_code',event.target.value)}/></label>
      <label>Contact Number<input value={form.company_phone} onChange={event=>setField('company_phone',event.target.value)}/></label>
      <label>Email Address<input type="email" value={form.company_email} onChange={event=>setField('company_email',event.target.value)}/></label>
    </section>
    <section className="panel form-grid">
      <h2>Buyer (Bill to)</h2>
      <label>Buyer / Company Name<input required value={form.customer_name} onChange={event=>setField('customer_name',event.target.value)} placeholder="Buyer name"/></label>
      <label className="full">Billing Address<textarea required value={form.customer_address} onChange={event=>setField('customer_address',event.target.value)} placeholder="Billing address"/></label>
      <label>GSTIN/UIN<input value={form.customer_gstin} onChange={event=>setField('customer_gstin',event.target.value)} placeholder="Optional"/></label>
      <label>State Name<input value={form.customer_state} onChange={event=>setField('customer_state',event.target.value)}/></label>
      <label>State Code<input value={form.customer_state_code} onChange={event=>setField('customer_state_code',event.target.value)}/></label>
      <label>Contact Number<input value={form.customer_phone} onChange={event=>setField('customer_phone',event.target.value)}/></label>
      <label>Email Address<input type="email" value={form.customer_email} onChange={event=>setField('customer_email',event.target.value)}/></label>
    </section>
    <section className="panel form-grid">
      <h2>Consignee (Ship to)</h2>
      <label className="invoice-check-row"><input type="checkbox" checked={form.same_as_billing} onChange={event=>setSameAsBilling(event.target.checked)}/><span>Same as billing address</span></label>
      <label>Consignee / Company Name<input disabled={form.same_as_billing} value={form.consignee_name} onChange={event=>setField('consignee_name',event.target.value)}/></label>
      <label className="full">Shipping Address<textarea disabled={form.same_as_billing} value={form.consignee_address} onChange={event=>setField('consignee_address',event.target.value)}/></label>
      <label>GSTIN/UIN<input disabled={form.same_as_billing} value={form.consignee_gstin} onChange={event=>setField('consignee_gstin',event.target.value)}/></label>
      <label>State Name<input disabled={form.same_as_billing} value={form.consignee_state} onChange={event=>setField('consignee_state',event.target.value)}/></label>
      <label>State Code<input disabled={form.same_as_billing} value={form.consignee_state_code} onChange={event=>setField('consignee_state_code',event.target.value)}/></label>
      <label>Contact Number<input disabled={form.same_as_billing} value={form.consignee_phone} onChange={event=>setField('consignee_phone',event.target.value)}/></label>
      <label>Email Address<input type="email" disabled={form.same_as_billing} value={form.consignee_email} onChange={event=>setField('consignee_email',event.target.value)}/></label>
    </section>
    <section className="panel form-grid">
      <h2>Company Bank Details</h2>
      <label>Account Holder Name<input value={form.bank_account_holder} onChange={event=>setField('bank_account_holder',event.target.value)}/></label>
      <label>Bank Name<input value={form.bank_name} onChange={event=>setField('bank_name',event.target.value)}/></label>
      <label>Account Number<input type="text" value={form.bank_account_number} onChange={event=>setField('bank_account_number',event.target.value)}/></label>
      <label>Branch Name<input value={form.bank_branch} onChange={event=>setField('bank_branch',event.target.value)}/></label>
      <label>IFSC Code<input value={form.bank_ifsc} onChange={event=>setField('bank_ifsc',event.target.value)}/></label>
    </section>
    <section className="panel form-grid">
      <h2>Invoice information</h2>
      <label>Invoice date<input type="date" value={form.invoice_date} onChange={event=>setField('invoice_date',event.target.value)}/></label>
      <label>Due date<input type="date" value={form.due_date} onChange={event=>setField('due_date',event.target.value)}/></label>
      <label>Place of supply<input value={form.place_of_supply} onChange={event=>setField('place_of_supply',event.target.value)}/></label>
      <label>Place state code<input value={form.place_state_code} onChange={event=>setField('place_state_code',event.target.value)}/></label>
      <label>Payment terms<input value={form.payment_terms} onChange={event=>setField('payment_terms',event.target.value)}/></label>
      <label>Payment status<select value={form.payment_status} onChange={event=>setField('payment_status',event.target.value)}><option value="unpaid">Unpaid</option><option value="paid">Paid</option></select></label>
      <label className="full">Notes<textarea value={form.notes} onChange={event=>setField('notes',event.target.value)}/></label>
      <section className="invoice-signature-panel invoice-form-signature">
        <h3>Digital Signature</h3>
        <p className="invoice-signature-note">The default General Quotation signature is selected for new invoices. A custom signature applies only to this invoice.</p>
        <div className="invoice-signature-actions">
          <div className="invoice-signature-upload-control">
            <span>UPLOAD DIFFERENT SIGNATURE (OPTIONAL)</span>
            <label className="button invoice-signature-upload">Choose File<input type="file" accept="image/png,image/jpeg" disabled={signatureBusy} onChange={uploadSignature}/></label>
          </div>
          <button type="button" className="button" disabled={signatureBusy||form.signature_image==='default'} onClick={()=>setField('signature_image','default')}>Restore Default</button>
        </div>
        <div className="invoice-signature-preview">
          {form.signature_image==='default'&&defaultSignaturePreview
            ? <img src={defaultSignaturePreview} alt="Default invoice signature"/>
            : typeof form.signature_image==='string'&&form.signature_image.startsWith('data:image/')
              ? <img src={form.signature_image} alt="Custom invoice signature"/>
              : <span>{form.signature_image==='default'?'Loading default signature preview...':'No signature selected. Choose Restore Default to add the default signature.'}</span>}
          <p>{form.signature_image==='default'?'Default signature selected automatically.':form.signature_image?'Custom signature selected for this invoice.':'This invoice has no signature.'}</p>
        </div>
      </section>
    </section>
    <div className="invoice-layout">
      <div>
        <section className="panel form-grid">
          <h2>Delivery &amp; Reference Details</h2>
          <label>Delivery Note<input value={form.delivery_note} onChange={event=>setField('delivery_note',event.target.value)}/></label>
          <label>Reference No.<input value={form.reference_no} onChange={event=>setField('reference_no',event.target.value)}/></label>
          <label>Reference Date<input type="date" value={form.reference_date} onChange={event=>setField('reference_date',event.target.value)}/></label>
          <label>Other References<input value={form.other_references} onChange={event=>setField('other_references',event.target.value)}/></label>
          <label>Buyer's Order No.<input value={form.buyers_order_no} onChange={event=>setField('buyers_order_no',event.target.value)}/></label>
          <label>Buyer's Order Date<input type="date" value={form.buyers_order_date} onChange={event=>setField('buyers_order_date',event.target.value)}/></label>
          <label>Dispatch Doc No.<input value={form.dispatch_document_no} onChange={event=>setField('dispatch_document_no',event.target.value)}/></label>
          <label>Delivery Note Date<input type="date" value={form.delivery_note_date} onChange={event=>setField('delivery_note_date',event.target.value)}/></label>
          <label>Dispatched Through<input value={form.dispatched_through} onChange={event=>setField('dispatched_through',event.target.value)}/></label>
          <label>Destination<input value={form.destination} onChange={event=>setField('destination',event.target.value)}/></label>
          <label className="full">Terms of Delivery<textarea value={form.terms_of_delivery} onChange={event=>setField('terms_of_delivery',event.target.value)}/></label>
        </section>
      </div>
      <aside className="panel total-panel"><h2>Invoice summary</h2>
        <div><span>Subtotal</span><b>₹{money(totals.subtotal)}</b></div>
        {String(form.company_state_code||'').trim()===String(form.place_state_code||'').trim() ? <><div><span>CGST</span><b>₹{money(totals.cgst)}</b></div><div><span>SGST</span><b>₹{money(totals.sgst)}</b></div></>
          : <div><span>IGST</span><b>₹{money(totals.igst)}</b></div>}
        <div className="grand"><span>Grand total</span><b>₹{money(totals.total)}</b></div>
      </aside>
    </div>
    <DeclarationsEditor declarations={form.declarations} onChange={setDeclarations}/>
    <section className="panel"><div className="panel-head"><h2>Products</h2><button type="button" className="button" onClick={()=>setForm(f=>({...f,items:[...f.items,{...blankItem}]}))}><Plus size={16}/>Add row</button></div>
      <div className="invoice-table"><table><colgroup><col style={{width:'25%'}}/><col style={{width:'11%'}}/><col style={{width:'8%'}}/><col style={{width:'8%'}}/><col style={{width:'10%'}}/><col style={{width:'11%'}}/><col style={{width:'9%'}}/><col style={{width:'12%'}}/><col style={{width:'6%'}}/></colgroup><thead><tr><th>Description</th><th>HSN/SAC</th><th>Unit</th><th>Qty</th><th>Price</th><th>Discount %</th><th>GST %</th><th>Amount</th><th></th></tr></thead>
      <tbody>{form.items.map((item,index)=><tr key={index}>
        <td><input value={item.description} onChange={event=>setItem(index,'description',event.target.value)}/></td>
        <td><input value={item.hsn_sac} onChange={event=>setItem(index,'hsn_sac',event.target.value)}/></td>
        <td><input value={item.unit} onChange={event=>setItem(index,'unit',event.target.value)}/></td>
        <td><input type="number" min="0" value={item.quantity} onChange={event=>setItem(index,'quantity',event.target.value)}/></td>
        <td><input type="number" min="0" value={item.unit_price} onChange={event=>setItem(index,'unit_price',event.target.value)}/></td>
        <td><input type="number" min="0" max="100" value={item.discount} onChange={event=>setItem(index,'discount',event.target.value)}/></td>
        <td><input type="number" min="0" max="100" value={item.gst_rate} onChange={event=>setItem(index,'gst_rate',event.target.value)}/></td>
        <td>₹{money(Number(item.quantity||0)*Number(item.unit_price||0)*(1-Number(item.discount||0)/100))}</td>
        <td><button type="button" className="icon-button danger" disabled={form.items.length===1} onClick={()=>setForm(f=>({...f,items:f.items.filter((_,n)=>n!==index)}))}><Trash2 size={15}/></button></td>
      </tr>)}</tbody></table></div>
    </section>
  </>
}
