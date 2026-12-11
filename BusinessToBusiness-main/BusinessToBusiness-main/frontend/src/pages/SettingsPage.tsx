import {useEffect,useState,type FormEvent} from 'react'
import {Building2,FileDigit,KeyRound,Save,ShieldCheck,UserRound} from 'lucide-react'
import {api,patch} from '../api/client'
import {useAuth} from '../app/AuthContext'
import {Button,Card,Notice,PageTitle} from '../components/UI'

export default function SettingsPage(){
  const {user,refresh,changePassword,clerkEnabled}=useAuth()
  const [s,setS]=useState<any>()
  const [name,setName]=useState(user?.name||'')
  const [phone,setPhone]=useState(user?.phone||'')
  const [savingProfile,setSavingProfile]=useState(false)
  const [profileNotice,setProfileNotice]=useState<{kind:'success'|'error';text:string}>()
  const [currentPassword,setCurrentPassword]=useState('')
  const [newPassword,setNewPassword]=useState('')
  const [confirmPassword,setConfirmPassword]=useState('')
  const [savingPassword,setSavingPassword]=useState(false)
  const [passwordNotice,setPasswordNotice]=useState<{kind:'success'|'error';text:string}>()
  useEffect(()=>{api('/api/v1/settings').then(setS)},[])
  useEffect(()=>{setName(user?.name||'');setPhone(user?.phone||'')},[user?.name,user?.phone])

  const saveProfile=async(event:FormEvent)=>{
    event.preventDefault()
    if(!name.trim()){setProfileNotice({kind:'error',text:'Name is required.'});return}
    setSavingProfile(true);setProfileNotice(undefined)
    try{
      await patch('/api/v1/auth/profile',{name:name.trim(),phone:phone.trim()||null})
      await refresh()
      setProfileNotice({kind:'success',text:'Profile updated. The new name will be used as the Internal owner.'})
    }catch(error){setProfileNotice({kind:'error',text:error instanceof Error?error.message:'Profile update failed.'})}
    finally{setSavingProfile(false)}
  }

  const savePassword=async(event:FormEvent)=>{
    event.preventDefault()
    if(newPassword.length<8){setPasswordNotice({kind:'error',text:'New password must contain at least 8 characters.'});return}
    if(newPassword!==confirmPassword){setPasswordNotice({kind:'error',text:'New password and confirmation do not match.'});return}
    setSavingPassword(true);setPasswordNotice(undefined)
    try{
      await changePassword(currentPassword,newPassword)
      setCurrentPassword('');setNewPassword('');setConfirmPassword('')
      setPasswordNotice({kind:'success',text:'Password changed successfully.'})
    }catch(error){setPasswordNotice({kind:'error',text:error instanceof Error?error.message:'Password change failed.'})}
    finally{setSavingPassword(false)}
  }

  if(!s)return <div className="loading">Loading settings...</div>
  return <>
    <PageTitle title="Settings" subtitle="Account profile, security and business defaults" badge={user?.role?.replaceAll('_',' ')||'Admin'}/>
    <div className="settings-account-grid">
      <Card className="settings-card">
        <div className="settings-card-head"><span><UserRound size={21}/></span><div><h3>Account Profile</h3><p>Controls your name across projects and documents</p></div></div>
        <form className="settings-form form-grid two" onSubmit={saveProfile}>
          {profileNotice&&<div className="span-2"><Notice kind={profileNotice.kind}>{profileNotice.text}</Notice></div>}
          <label>Display Name<input value={name} onChange={event=>setName(event.target.value)} maxLength={120} required/></label>
          <label>Phone Number<input type="tel" value={phone} onChange={event=>setPhone(event.target.value)} maxLength={60} placeholder="Enter phone number"/></label>
          <label className="span-2">Login Email<input value={user?.email||''} disabled aria-describedby="email-help"/></label>
          <p id="email-help" className="muted span-2">Your display name is used for Internal owner and Prepared by. Login email remains managed by authentication.</p>
          <div className="span-2"><Button type="submit" disabled={savingProfile}><Save size={16}/>{savingProfile?'Saving...':'Save Profile'}</Button></div>
        </form>
      </Card>
      <Card className="settings-card">
        <div className="settings-card-head"><span><KeyRound size={21}/></span><div><h3>Change Password</h3><p>Update the password for this administrator account</p></div></div>
        <form className="settings-form form-grid two" onSubmit={savePassword}>
          {passwordNotice&&<div className="span-2"><Notice kind={passwordNotice.kind}>{passwordNotice.text}</Notice></div>}
          <label className="span-2">Current Password<input type="password" autoComplete="current-password" value={currentPassword} onChange={event=>setCurrentPassword(event.target.value)} required/></label>
          <label>New Password<input type="password" autoComplete="new-password" minLength={8} value={newPassword} onChange={event=>setNewPassword(event.target.value)} required/></label>
          <label>Confirm New Password<input type="password" autoComplete="new-password" minLength={8} value={confirmPassword} onChange={event=>setConfirmPassword(event.target.value)} required/></label>
          <p className="muted span-2">Use at least 8 characters with uppercase, lowercase, a number and a symbol.{clerkEnabled?' This updates your secure Clerk login.':''}</p>
          <div className="span-2"><Button type="submit" disabled={savingPassword}><KeyRound size={16}/>{savingPassword?'Changing...':'Change Password'}</Button></div>
        </form>
      </Card>
    </div>
    <div className="settings-grid">
      <Card className="settings-card"><div className="settings-card-head"><span><Building2 size={21}/></span><div><h3>Company Information</h3><p>Legal and contact identity</p></div></div><dl className="info-list"><div><dt>Company</dt><dd>{s.company_name}</dd></div><div><dt>GSTIN</dt><dd>{s.company_gstin}</dd></div><div><dt>PAN</dt><dd>{s.company_pan}</dd></div><div><dt>Address</dt><dd>{s.company_address}</dd></div><div><dt>Email</dt><dd>{s.company_email}</dd></div></dl></Card>
      <Card className="settings-card"><div className="settings-card-head"><span><FileDigit size={21}/></span><div><h3>Document Numbering</h3><p>Server-managed number sequences</p></div></div><dl className="info-list"><div><dt>Inquiry</dt><dd>ANIPL0001</dd></div><div><dt>Quotation</dt><dd>{s.quotation_prefix}-YYYY-0001</dd></div><div><dt>Order</dt><dd>{s.order_prefix}-YYYY-0001</dd></div><div><dt>Invoice</dt><dd>{s.invoice_prefix}-YYYY-0001</dd></div></dl></Card>
      <Card className="settings-card security-card"><div className="settings-card-head"><span><ShieldCheck size={21}/></span><div><h3>Security & Deployment</h3><p>Production configuration policy</p></div></div><p className="muted">Sensitive values remain environment-driven. Configure production secrets, tax data, bank details and TLS in the deployment environment.</p><div className="security-checks"><span>Environment secrets</span><span>HTTP-only sessions</span><span>CSRF protection</span><span>Role-based permissions</span></div></Card>
    </div>
  </>
}
