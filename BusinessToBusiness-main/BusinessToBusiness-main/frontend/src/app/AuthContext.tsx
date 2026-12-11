import {createContext,useCallback,useContext,useEffect,useMemo,useState,type ReactNode} from 'react'
import {useAuth as useClerkAuth,useClerk,useUser as useClerkUser} from '@clerk/react'
import {api,post,resetSessionState,clearProtectedState,setAuthTokenProvider} from '../api/client'
import type {User} from '../types'

type AuthCtx={user:User|null;loading:boolean;clerkEnabled:boolean;login:(email:string,password:string)=>Promise<User>;logout:()=>Promise<void>;refresh:()=>Promise<void>;changePassword:(currentPassword:string,newPassword:string)=>Promise<void>}
type ClerkPasswordIssue={code?:string;message?:string;longMessage?:string}
const clerkPasswordMessage=(reason:unknown)=>{
  const issue=(reason as {errors?:ClerkPasswordIssue[]})?.errors?.[0]
  if(issue?.code==='form_password_incorrect')return 'Current password is incorrect. Enter the password you currently use to sign in, or the temporary password provided by your administrator.'
  return issue?.longMessage||issue?.message||(reason instanceof Error?reason.message:'Password change failed.')
}
const Ctx=createContext<AuthCtx|null>(null)
function LegacyAuthProvider({children}:{children:ReactNode}){
  const [user,setUser]=useState<User|null>(null); const [loading,setLoading]=useState(true)
  const refresh=useCallback(async()=>{try{const x=await api<{user:User}>('/api/v1/auth/me');setUser(x.user)}catch{setUser(null)}},[])
  useEffect(()=>{setAuthTokenProvider(null);refresh().finally(()=>setLoading(false));return()=>setAuthTokenProvider(null)},[refresh])
  useEffect(()=>{const expired=()=>{setUser(null);sessionStorage.clear()};window.addEventListener('auth-expired',expired);return()=>window.removeEventListener('auth-expired',expired)},[])
  const login=async(email:string,password:string)=>{const x=await post<{user:User}>('/api/v1/auth/login',{email:email.trim().toLowerCase(),password});setUser(x.user);resetSessionState();clearProtectedState();return x.user}
  const logout=async()=>{try{await post('/api/v1/auth/logout')}finally{setUser(null);clearProtectedState(false);sessionStorage.clear()}}
  const changePassword=async(currentPassword:string,newPassword:string)=>{await post('/api/v1/auth/change-password',{current_password:currentPassword,new_password:newPassword});await refresh()}
  return <Ctx.Provider value={useMemo(()=>({user,loading,clerkEnabled:false,login,logout,refresh,changePassword}),[user,loading,refresh])}>{children}</Ctx.Provider>
}

function ClerkAuthProvider({children}:{children:ReactNode}){
  const {isLoaded,isSignedIn,getToken}=useClerkAuth();const {signOut}=useClerk();const {user:clerkUser}=useClerkUser()
  const [user,setUser]=useState<User|null>(null);const [loading,setLoading]=useState(true)
  const refresh=useCallback(async()=>{if(!isLoaded||!isSignedIn){setUser(null);return}try{const x=await api<{user:User}>('/api/v1/auth/me');setUser(x.user);resetSessionState()}catch(reason){setUser(null);if((reason as {status?:number}).status===401)await signOut({redirectUrl:'/login'})}},[isLoaded,isSignedIn,signOut])
  useEffect(()=>{setAuthTokenProvider(()=>getToken());return()=>setAuthTokenProvider(null)},[getToken])
  useEffect(()=>{if(!isLoaded)return;refresh().finally(()=>setLoading(false))},[isLoaded,isSignedIn,refresh])
  useEffect(()=>{const expired=()=>{setUser(null);sessionStorage.clear()};window.addEventListener('auth-expired',expired);return()=>window.removeEventListener('auth-expired',expired)},[])
  const login=async()=>{throw new Error('Use the Clerk sign-in form.')}
  const logout=async()=>{await signOut({redirectUrl:'/login'});setUser(null);clearProtectedState(false);sessionStorage.clear()}
  const changePassword=async(currentPassword:string,newPassword:string)=>{if(!clerkUser)throw new Error('Clerk account is unavailable.');try{await clerkUser.updatePassword({currentPassword,newPassword,signOutOfOtherSessions:true})}catch(reason){throw new Error(clerkPasswordMessage(reason))}try{await post('/api/v1/auth/clerk-password-confirmed')}catch{throw new Error('Your password was changed, but the application could not finish updating your session. Sign out, sign in with the new password, and try again.')}await refresh()}
  return <Ctx.Provider value={useMemo(()=>({user,loading:loading||!isLoaded,clerkEnabled:true,login,logout,refresh,changePassword}),[user,loading,isLoaded,refresh,clerkUser])}>{children}</Ctx.Provider>
}

export function AuthProvider({children,clerkEnabled=false}:{children:ReactNode;clerkEnabled?:boolean}){return clerkEnabled?<ClerkAuthProvider>{children}</ClerkAuthProvider>:<LegacyAuthProvider>{children}</LegacyAuthProvider>}
export function useAuth(){const c=useContext(Ctx);if(!c)throw new Error('AuthProvider missing');return c}
