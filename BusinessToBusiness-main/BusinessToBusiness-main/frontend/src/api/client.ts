const readCookie=(name:string)=>document.cookie.split('; ').find(x=>x.startsWith(name+'='))?.split('=')[1]

let refreshPromise:Promise<number>|null=null
let sessionRejected=false
let authTokenProvider:(()=>Promise<string|null>)|null=null
export function setAuthTokenProvider(provider:(()=>Promise<string|null>)|null){authTokenProvider=provider}
export function resetSessionState(){sessionRejected=false}
export function clearProtectedState(refetch=true){
  if(typeof window!=="undefined") window.dispatchEvent(new CustomEvent('protected-state-cleared',{detail:{refetch}}))
}
function sessionFailed(){
  if(sessionRejected)return
  sessionRejected=true
  clearProtectedState(false)
  if(typeof window!=="undefined") window.dispatchEvent(new Event('auth-expired'))
}

function refreshSession(){
  if(!refreshPromise){
    const headers=new Headers()
    const csrf=readCookie('csrf_token')
    if(csrf) headers.set('X-CSRF-Token',decodeURIComponent(csrf))
    refreshPromise=fetch('/api/v1/auth/refresh',{method:'POST',headers,credentials:'include'})
      .then(response=>response.ok?200:([401,403].includes(response.status)?401:503))
      .catch(()=>503)
      .finally(()=>{refreshPromise=null})
  }
  return refreshPromise
}

export async function raw(path:string, init:RequestInit={}, retry=true){
  const headers=new Headers(init.headers||{})
  if(authTokenProvider && !headers.has('Authorization')){
    const token=await authTokenProvider()
    if(token)headers.set('Authorization',`Bearer ${token}`)
  }
  if(init.body && !(init.body instanceof FormData) && !headers.has('Content-Type')) headers.set('Content-Type','application/json')
  const method=(init.method||'GET').toUpperCase()
  if(!['GET','HEAD','OPTIONS'].includes(method)){
    const csrf=readCookie('csrf_token'); if(csrf) headers.set('X-CSRF-Token',decodeURIComponent(csrf))
  }
  const application=typeof window!=="undefined"?window.location?.pathname?.match(/^\/app\/(lighting|automation)(?:\/|$)/)?.[1]:undefined
  if(application)headers.set('X-Application',application.toUpperCase())
  const res=await fetch(path,{...init,headers,credentials:'include'})
  if(res.status===401 && !path.includes('/auth/login') && !path.includes('/auth/activate-invitation')){
    if(retry && !headers.has('Authorization') && !sessionRejected && readCookie('csrf_token') && !path.includes('/auth/refresh')){
      const refreshed=await refreshSession()
      if(refreshed===200) return raw(path,init,false)
      if(refreshed===503)return new Response(JSON.stringify({detail:'Session service is temporarily unavailable; retry shortly.'}),{status:503,headers:{'Content-Type':'application/json'}})
    }
    sessionFailed()
  }
  if(res.status===403 && !path.includes("/auth/"))clearProtectedState(false)
  if(res.ok && !['GET','HEAD','OPTIONS'].includes(method) && /\/users(?:\/|$)|\/customer-invitations(?:\/|$)|\/auth\/(?:logout|change-password)/.test(path))clearProtectedState()
  return res
}

type ApiValidationError={loc?:Array<string|number>;msg?:string}

export function formatApiError(detail:unknown,status:number){
  if(typeof detail==='string' && detail.trim()) return detail
  if(Array.isArray(detail)){
    const messages=detail.map((item:ApiValidationError)=>{
      const location=item?.loc?.filter(part=>part!=='body').join('.')
      const message=item?.msg||'Invalid value'
      return location?`${location}: ${message}`:message
    }).filter(Boolean)
    if(messages.length) return messages.join('; ')
  }
  return `Request failed (${status})`
}

export async function api<T>(path:string, init:RequestInit={}):Promise<T>{
  const res=await raw(path,init)
  if(!res.ok){let detail:unknown;try{detail=(await res.json()).detail}catch{}throw Object.assign(new Error(formatApiError(detail,res.status)),{status:res.status})}
  if(res.status===204) return undefined as T
  return res.json()
}
export const post=<T>(path:string,body?:unknown)=>api<T>(path,{method:'POST',body:body===undefined?undefined:JSON.stringify(body)})
export const patch=<T>(path:string,body?:unknown)=>api<T>(path,{method:'PATCH',body:body===undefined?undefined:JSON.stringify(body)})
export const del=<T>(path:string)=>api<T>(path,{method:'DELETE'})
export function openServerFile(path:string){ window.open(path,'_blank','noopener,noreferrer') }
function filenameFromDisposition(disposition:string){
  const encoded=/filename\*=UTF-8''([^;]+)/i.exec(disposition)
  if(encoded?.[1]){try{return decodeURIComponent(encoded[1].replace(/^"|"$/g,''))}catch{}}
  const match=/filename="?([^";]+)"?/i.exec(disposition)
  return match?.[1]
}
function filenameFromPath(path:string,fallback:string,contentType:string){
  const clean=fallback&&fallback!=='download'?fallback:''
  if(clean)return clean
  const pathname=path.split('?')[0]
  const last=pathname.split('/').filter(Boolean).pop()||''
  if(last.includes('.') && !/^[0-9a-f-]{20,}$/i.test(last))return last
  if(contentType.includes('pdf')||pathname.endsWith('.pdf'))return 'download.pdf'
  if(contentType.includes('spreadsheet')||pathname.endsWith('.xlsx'))return 'download.xlsx'
  if(contentType.includes('csv')||pathname.endsWith('.csv'))return 'download.csv'
  return 'download'
}
export async function receiveServerFile(path:string,mode:'preview'|'download'='preview',fallbackFilename='download'){
  // Open the tab while the user's click is still active; browsers block it after an await.
  const previewWindow=mode==='preview'?window.open('','_blank'):null
  if(mode==='preview' && !previewWindow) throw new Error('Your browser blocked the preview window.')
  if(previewWindow) previewWindow.opener=null
  try{
    if(mode==='preview'){
      previewWindow!.location.replace(path)
      return
    }
    const response=await raw(path)
    if(!response.ok){let message=`Download failed (${response.status})`;try{const value=await response.json();message=value.detail||message}catch{}throw new Error(message)}
    const blob=await response.blob()
    const url=URL.createObjectURL(blob)
    const disposition=response.headers.get('Content-Disposition')||''
    const filename=filenameFromDisposition(disposition)||filenameFromPath(path,fallbackFilename,response.headers.get('Content-Type')||blob.type)
    const anchor=document.createElement('a')
    anchor.href=url;anchor.download=filename;document.body.appendChild(anchor);anchor.click();anchor.remove()
    URL.revokeObjectURL(url)
  }catch(error){
    previewWindow?.close()
    throw error
  }
}

const safeFilenamePart=(value:string)=>value.replace(/[^A-Za-z0-9._-]+/g,'-').replace(/^-+|-+$/g,'')||'Document'

export const quotationFilename=(quotationNumber:string)=>`Quotation_${safeFilenamePart(quotationNumber)}.pdf`
export const invoiceFilename=(invoiceNumber:string)=>`Invoice_${safeFilenamePart(invoiceNumber)}.pdf`

export const quotationPdfPath=(quotationId:string,download=false)=>
  `/api/v1/quotations/${encodeURIComponent(quotationId)}/pdf${download?'?download=true':''}`

export const invoicePdfPath=(invoiceId:string,download=false)=>
  `/api/v1/invoices/${encodeURIComponent(invoiceId)}/pdf${download?'?download=true':''}`

export const projectBookPath=(projectId:string,download=false)=>
  `/api/v1/projects/${encodeURIComponent(projectId)}/book.pdf${download?'?download=true':''}`

export const buildingBookPath=(projectId:string,buildingId:string,download=false)=>
  `/api/v1/projects/${encodeURIComponent(projectId)}/buildings/${encodeURIComponent(buildingId)}/book.pdf${download?'?download=true':''}`

export const viewQuotation=(quotationId:string,quotationNumber:string)=>
  receiveServerFile(quotationPdfPath(quotationId),'preview',quotationFilename(quotationNumber))

export const downloadQuotation=(quotationId:string,quotationNumber:string)=>
  receiveServerFile(quotationPdfPath(quotationId,true),'download',quotationFilename(quotationNumber))

export const viewInvoice=(invoiceId:string,invoiceNumber:string)=>
  receiveServerFile(invoicePdfPath(invoiceId),'preview',invoiceFilename(invoiceNumber))

export const downloadInvoice=(invoiceId:string,invoiceNumber:string)=>
  receiveServerFile(invoicePdfPath(invoiceId,true),'download',invoiceFilename(invoiceNumber))
