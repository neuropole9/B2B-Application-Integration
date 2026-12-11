import {useState,type FormEvent} from 'react'
import {KeyRound,ShieldCheck} from 'lucide-react'
import {useNavigate} from 'react-router-dom'
import {accountLanding} from '../app/application'
import {useAuth} from '../app/AuthContext'
import {Button,Card,Notice,PageTitle} from '../components/UI'

export default function ChangePasswordPage(){
  const {user,changePassword}=useAuth()
  const navigate=useNavigate()
  const [currentPassword,setCurrentPassword]=useState('')
  const [newPassword,setNewPassword]=useState('')
  const [confirmPassword,setConfirmPassword]=useState('')
  const [busy,setBusy]=useState(false)
  const [notice,setNotice]=useState<{kind:'success'|'error';text:string}>()

  const submit=async(event:FormEvent)=>{
    event.preventDefault()
    if(newPassword.length<8){setNotice({kind:'error',text:'New password must contain at least 8 characters.'});return}
    if(newPassword!==confirmPassword){setNotice({kind:'error',text:'New password and confirmation do not match.'});return}
    setBusy(true);setNotice(undefined)
    try{
      await changePassword(currentPassword,newPassword)
      setNotice({kind:'success',text:'Password changed successfully.'})
      if(user)navigate(accountLanding({...user,must_change_password:false}),{replace:true})
    }catch(error){setNotice({kind:'error',text:error instanceof Error?error.message:'Password change failed.'})}
    finally{setBusy(false)}
  }

  const rules=[newPassword.length>=8,/[A-Z]/.test(newPassword),/[a-z]/.test(newPassword),/\d/.test(newPassword),/[^A-Za-z0-9]/.test(newPassword)]
  return <div className="password-page">
    <PageTitle title="Set a New Password" subtitle={user?.must_change_password?'Secure your account before continuing to the application.':'Update your account password.'} badge="Account security"/>
    {notice&&<Notice kind={notice.kind}>{notice.text}</Notice>}
    <Card className="password-card">
      <div className="password-card-head"><span><ShieldCheck size={24}/></span><div><h2>Protect your account</h2><p>Choose a strong password that you do not use anywhere else.</p></div></div>
      <form onSubmit={submit} className="password-form">
        <label>Current password<input type="password" autoComplete="current-password" value={currentPassword} onChange={e=>setCurrentPassword(e.target.value)} placeholder="Enter your current or temporary password" required/><small>For a newly created account, enter the temporary password provided by your administrator.</small></label>
        <div className="password-fields"><label>New password<input type="password" autoComplete="new-password" minLength={8} value={newPassword} onChange={e=>setNewPassword(e.target.value)} placeholder="Create a new password" required/></label><label>Confirm new password<input type="password" autoComplete="new-password" minLength={8} value={confirmPassword} onChange={e=>setConfirmPassword(e.target.value)} placeholder="Enter it again" required/></label></div>
        <div className="password-requirements"><b>Password requirements</b><div>{[['8 or more characters',rules[0]],['Uppercase letter',rules[1]],['Lowercase letter',rules[2]],['Number',rules[3]],['Symbol',rules[4]]].map(([label,ok])=><span className={ok?'met':''} key={String(label)}>{ok?'✓':'○'} {label}</span>)}</div></div>
        <Button type="submit" disabled={busy||!rules.every(Boolean)||newPassword!==confirmPassword}><KeyRound size={16}/> {busy?'Changing password…':'Save new password'}</Button>
      </form>
    </Card>
  </div>
}
