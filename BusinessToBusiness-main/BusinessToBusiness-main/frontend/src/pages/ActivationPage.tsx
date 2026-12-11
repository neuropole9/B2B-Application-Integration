import {useEffect,useState,type FormEvent} from 'react'
import {Link,useSearchParams} from 'react-router-dom'
import {Eye,EyeOff,LockKeyhole} from 'lucide-react'
import {api,post} from '../api/client'
import {Button,Notice} from '../components/UI'

type InvitationInfo={email:string;name:string;phone?:string|null;role:string;email_locked:boolean}
export default function ActivationPage(){
  const [search]=useSearchParams();const token=search.get('token')||''
  const [info,setInfo]=useState<InvitationInfo>();const [name,setName]=useState(''),[phone,setPhone]=useState('')
  const [password,setPassword]=useState(''),[confirmation,setConfirmation]=useState(''),[show,setShow]=useState(false)
  const [busy,setBusy]=useState(false),[success,setSuccess]=useState(false),[error,setError]=useState('')
  useEffect(()=>{if(!token)return;api<InvitationInfo>(`/api/v1/auth/invitation-info?token=${encodeURIComponent(token)}`).then(x=>{setInfo(x);setName(x.name||'');setPhone(x.phone||'')}).catch(e=>setError(e.message))},[token])
  async function submit(event:FormEvent){
    event.preventDefault();setError('')
    if(password!==confirmation){setError('Passwords do not match.');return}
    setBusy(true)
    try{await post('/api/v1/auth/activate-invitation',{token,password,name:name.trim(),phone:phone.trim()||null});setSuccess(true);setPassword('');setConfirmation('')}
    catch(reason){setError(reason instanceof Error?reason.message:'Account setup failed.')}
    finally{setBusy(false)}
  }
  return <div className="login-page"><div className="login-visual"><div className="login-overlay"><h1>AlphaNumeric</h1><p>Secure account registration</p></div></div><div className="login-panel"><form className="login-card activation-card" onSubmit={submit}><h2>Complete your registration</h2>{success?<><Notice kind="success">Account activated. Sign in using <b>{info?.email}</b> and the password you just created.</Notice><Link className="btn btn-primary" to="/login">Continue to sign in</Link></>:<><p>Confirm your details and choose a secure password. Your login email is fixed by the administrator and cannot be changed here.</p>{!token&&<Notice kind="error">The activation token is missing. Ask your administrator to resend onboarding.</Notice>}{info&&<><label>Email / login ID<div className="input-icon locked-input"><input value={info.email} readOnly/><LockKeyhole size={17}/></div></label><div className="form-grid"><label>Full name<input value={name} required maxLength={120} onChange={e=>setName(e.target.value)}/></label><label>Phone<input value={phone} maxLength={60} onChange={e=>setPhone(e.target.value)}/></label></div></>}<label>Password<div className="input-icon"><input type={show?'text':'password'} autoComplete="new-password" minLength={8} maxLength={128} required value={password} onChange={e=>setPassword(e.target.value)}/><button type="button" aria-label={show?'Hide passwords':'Show passwords'} onClick={()=>setShow(!show)}>{show?<EyeOff size={18}/>:<Eye size={18}/>}</button></div></label><label>Confirm password<input type={show?'text':'password'} autoComplete="new-password" required value={confirmation} onChange={e=>setConfirmation(e.target.value)}/></label><small className="muted">Minimum 8 characters with uppercase, lowercase, number and symbol.</small>{error&&<Notice kind="error">{error} Ask your administrator to resend if the link has expired or was revoked.</Notice>}<Button type="submit" disabled={busy||!token||!info}>{busy?'Activating…':'Activate account'}</Button></>}<p><Link to="/login">Return to sign in</Link></p></form></div></div>
}
