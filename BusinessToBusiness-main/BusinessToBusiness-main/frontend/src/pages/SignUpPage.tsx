import {Navigate} from 'react-router-dom'
import {SignUp} from '@clerk/react'
import {useAuth} from '../app/AuthContext'

export default function SignUpPage(){
  const {clerkEnabled}=useAuth()
  if(!clerkEnabled)return <Navigate to="/login" replace/>
  return <div className="login-page"><div className="login-visual"><div className="login-overlay"><img className="login-logo dark" src="/branding/alphanumeric-logo-dark.png" alt="AlphaNumeric Innovations"/><p>Smart Solutions.<br/>Brighter Spaces.</p><small>Lighting · Automation · B2B Project Management</small></div></div><div className="login-panel"><SignUp routing="path" path="/sign-up" signInUrl="/login" forceRedirectUrl="/"/></div></div>
}
