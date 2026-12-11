import {useEffect,useMemo,useState} from 'react'
import {KeyRound,Layers3,Pencil,RefreshCw,ShieldCheck,Trash2,UserRoundPlus,Users} from 'lucide-react'
import {api,del,post} from '../api/client'
import {useAuth} from '../app/AuthContext'
import {Button,Card,Modal,Notice,PageTitle,Status} from '../components/UI'
import type {ProjectSummary,User,Workspace} from '../types'

type ManagedUser=User&{project_ids?:string[]}
const applications:Workspace[]=['LIGHTING','AUTOMATION']
const permissionOptions=[
  ['projects.view_own','View assigned projects'],['products.view','View products'],
  ['documents.view','View documents'],['reports.view','View reports'],
  ['catalogue.view','View catalogue'],['rooms.manage','Manage rooms'],
  ['room_products.manage','Manage room products'],['commercial.documents.view','View commercial documents'],
  ['commercial.prices.view','View prices'],['requests.create','Create requests'],
  ['proposals.decide','Approve proposals'],['quotations.accept','Accept quotations'],
] as const
const readOnlyPermissions=['projects.view_own','products.view','documents.view','reports.view']
const makePassword=()=>`An!${crypto.getRandomValues(new Uint32Array(2)).join('Z')}a9`
const empty=()=>({name:'',email:'',phone:'',role:'USER',temporary_password:makePassword(),project_ids:[] as string[]})
const toggle=(values:string[],value:string)=>values.includes(value)?values.filter(item=>item!==value):[...values,value]

export default function AccountManagementPage(){
  const {user,clerkEnabled}=useAuth()
  const [rows,setRows]=useState<ManagedUser[]>([]),[projects,setProjects]=useState<ProjectSummary[]>([])
  const [form,setForm]=useState(empty),[busy,setBusy]=useState('')
  const [editing,setEditing]=useState<ManagedUser>(),[editProjects,setEditProjects]=useState<string[]>([])
  const [editWorkspaces,setEditWorkspaces]=useState<Workspace[]>([]),[editPermissions,setEditPermissions]=useState<string[]>([])
  const [notice,setNotice]=useState<{kind:'success'|'error'|'warning';text:string}>()
  const superAdmin=user?.role==='SUPER_ADMIN'
  const load=async()=>{try{const [accounts,available]=await Promise.all([api<ManagedUser[]>('/api/v1/users'),api<ProjectSummary[]>('/api/v1/projects?all_workspaces=true')]);setRows(accounts);setProjects(available)}catch(e){setNotice({kind:'error',text:e instanceof Error?e.message:'Could not load access management.'})}}
  useEffect(()=>{void load()},[])
  const admins=useMemo(()=>rows.filter(x=>x.role==='ADMIN'),[rows]),users=useMemo(()=>rows.filter(x=>x.role==='USER'),[rows])
  const toggleProject=(id:string)=>setForm(value=>({...value,project_ids:toggle(value.project_ids,id)}))
  const create=async()=>{setBusy('create');setNotice(undefined);try{await post('/api/v1/users',form);setNotice({kind:'success',text:`${form.role==='ADMIN'?'Administrator':'User'} created. Share the temporary password securely; Clerk will verify their email before access.`});setForm(empty());await load()}catch(e){setNotice({kind:'error',text:e instanceof Error?e.message:'Could not create account.'})}finally{setBusy('')}}
  const status=async(row:ManagedUser,next:'ACTIVE'|'DISABLED')=>{if(next==='DISABLED'&&!window.confirm(`Stop all application access for ${row.name}?`))return;setBusy(row.id);try{await post(`/api/v1/users/${row.id}/status`,{status:next});await load();setNotice({kind:'success',text:`${row.name} is now ${next.toLowerCase()}.`})}catch(e){setNotice({kind:'error',text:e instanceof Error?e.message:'Status update failed.'})}finally{setBusy('')}}
  const remove=async(row:ManagedUser)=>{const owned=(row.project_ids||[]).map(id=>projects.find(project=>project.id===id)?.name).filter(Boolean);const transfer=owned.length?`\n\nOwned projects will be safely transferred to your Super Admin account:\n• ${owned.join('\n• ')}`:'';const confirmation=window.prompt(`Permanently delete ${row.name}? This removes the login, sessions, invitations and project access and cannot be undone.${transfer}\n\nType the email address to confirm:\n${row.email}`);if(confirmation?.trim().toLowerCase()!==row.email.trim().toLowerCase()){if(confirmation!==null)setNotice({kind:'warning',text:'Account deletion cancelled because the email did not match.'});return}setBusy(row.id);try{await del(`/api/v1/users/${row.id}`);await load();setNotice({kind:'success',text:`${row.name} was permanently deleted.${owned.length?' Their projects were transferred to your account.':''}`})}catch(e){setNotice({kind:'error',text:e instanceof Error?e.message:'Could not permanently delete the account.'});requestAnimationFrame(()=>window.scrollTo({top:0,behavior:'smooth'}))}finally{setBusy('')}}
  const openAccess=(row:ManagedUser)=>{setEditing(row);setEditProjects(row.project_ids||[]);setEditWorkspaces(row.workspaces||[]);setEditPermissions(row.permissions?.length?row.permissions:readOnlyPermissions)}
  const saveAccess=async()=>{if(!editing)return;setBusy(editing.id);try{await api(`/api/v1/users/${editing.id}/access`,{method:'PUT',body:JSON.stringify({project_ids:editProjects,workspaces:editWorkspaces,permissions:editing.role==='USER'?editPermissions:[]})});setEditing(undefined);await load();setNotice({kind:'success',text:`Access updated for ${editing.name}. Their existing sessions were signed out so the new access takes effect immediately.`})}catch(e){setNotice({kind:'error',text:e instanceof Error?e.message:'Could not update access.'})}finally{setBusy('')}}
  const projectNames=(ids:string[]=[])=>ids.map(id=>projects.find(p=>p.id===id)?.name).filter(Boolean).join(', ')||'None'
  const valid=form.name.trim()&&form.email.trim()&&form.temporary_password.length>=8&&(form.role==='ADMIN'||form.project_ids.length>0)
  const accessValid=Boolean(editWorkspaces.length&&(editing?.role==='ADMIN'||editProjects.length))

  return <>
    <PageTitle title="Access Management" subtitle={superAdmin?'Create accounts and control their applications, projects and permissions.':'Create users for your projects and control their access.'} badge={superAdmin?'Super Admin':'Admin'}/>
    {notice&&<Notice kind={notice.kind}>{notice.text}</Notice>}
    <div className="access-management-grid">
      <Card className="access-create-card">
        <div className="section-head"><div><h2><UserRoundPlus size={20}/> Create account</h2><p className="muted">Create the account first, then use Edit access at any time to add applications, projects or permissions.</p></div></div>
        <div className="form-grid two">
          <label>Full name *<input value={form.name} onChange={e=>setForm(v=>({...v,name:e.target.value}))}/></label>
          <label>Email / login ID *<input type="email" value={form.email} onChange={e=>setForm(v=>({...v,email:e.target.value}))}/></label>
          <label>Phone<input value={form.phone} onChange={e=>setForm(v=>({...v,phone:e.target.value}))}/></label>
          {superAdmin&&<label>Role<select value={form.role} onChange={e=>setForm(v=>({...v,role:e.target.value,project_ids:[]}))}><option value="USER">User / customer</option><option value="ADMIN">Administrator</option></select></label>}
          <label className="span-2">Temporary password *<span className="input-action"><input type="text" minLength={8} value={form.temporary_password} onChange={e=>setForm(v=>({...v,temporary_password:e.target.value}))}/><Button type="button" variant="secondary" onClick={()=>setForm(v=>({...v,temporary_password:makePassword()}))}><KeyRound size={15}/> Generate</Button></span></label>
          <fieldset className="span-2 access-workspaces"><legend>{form.role==='ADMIN'?'Initial managed projects':'Initial project access'} *</legend>{projects.length?<div className="access-initial-project-grid">{projects.map(project=><label key={project.id} className={form.project_ids.includes(project.id)?'selected':''}><input type="checkbox" checked={form.project_ids.includes(project.id)} onChange={()=>toggleProject(project.id)}/><span><b>{project.name}</b><small>{project.workspaces.join(' + ')}</small></span></label>)}</div>:<span className="muted">No projects are available to assign.</span>}</fieldset>
        </div>
        <Button disabled={busy==='create'||!valid} onClick={create}><UserRoundPlus size={16}/>{busy==='create'?'Creating…':'Create account'}</Button>
        {!clerkEnabled&&<Notice kind="warning">Clerk is not active yet. The account will use the current local sign-in until Clerk keys are configured.</Notice>}
      </Card>
      <Card className="access-summary-card"><h2><ShieldCheck size={20}/> Access model</h2><div className="access-rules"><div><b>Applications</b><span>Grant Lighting, Automation, or both to the same account.</span></div><div><b>Projects</b><span>Add or remove multiple projects whenever responsibilities change.</span></div><div><b>Permissions</b><span>Choose view-only access or allow specific project actions.</span></div></div><div className="access-counts"><span><Users size={18}/> {rows.length} accounts</span>{superAdmin&&<span>{admins.length} admins</span>}<span>{users.length} users</span></div></Card>
    </div>

    <Card className="table-card access-account-table"><div className="section-head"><h2>Managed accounts</h2><Button variant="secondary" onClick={()=>void load()}><RefreshCw size={15}/> Refresh</Button></div><div className="table-wrap"><table><thead><tr><th>Account</th><th>Role</th><th>Applications</th><th>Projects</th><th>Status</th><th>Last login</th><th>Actions</th></tr></thead><tbody>{rows.map(row=><tr key={row.id}><td><b>{row.name}</b><small>{row.email}</small><small>{row.phone||'No phone'}</small></td><td>{row.role.replaceAll('_',' ')}</td><td><div className="access-app-badges">{row.role==='SUPER_ADMIN'?<span>ALL</span>:row.workspaces.length?row.workspaces.map(value=><span key={value}>{value}</span>):<small>None</small>}</div></td><td className="access-project-cell">{projectNames(row.project_ids)}</td><td><Status value={row.status}/></td><td>{row.last_login?new Date(row.last_login).toLocaleString():'Never'}</td><td><div className="button-row">{['ADMIN','USER'].includes(row.role)&&<Button variant="secondary" disabled={busy===row.id} onClick={()=>openAccess(row)}><Pencil size={14}/> Edit access</Button>}{row.status==='DISABLED'?<><Button disabled={busy===row.id} onClick={()=>status(row,'ACTIVE')}>Restore</Button><Button variant="danger" disabled={busy===row.id||row.id===user?.id} onClick={()=>remove(row)}><Trash2 size={14}/> Delete</Button></>:<Button variant="danger" disabled={busy===row.id||row.id===user?.id} onClick={()=>status(row,'DISABLED')}>Stop access</Button>}</div></td></tr>)}</tbody></table></div></Card>

    <Modal open={Boolean(editing)} title={editing?`Edit access — ${editing.name}`:'Edit access'} onClose={()=>setEditing(undefined)} className="managed-access-modal" footer={<><Button variant="secondary" onClick={()=>setEditing(undefined)}>Cancel</Button><Button disabled={!accessValid||busy===editing?.id} onClick={saveAccess}>{busy===editing?.id?'Saving…':'Save access'}</Button></>}>
      {editing&&<div className="managed-access-editor">
        <div className="access-editor-intro"><span><Layers3 size={20}/></span><div><b>{editing.email}</b><p>Changes apply immediately. Existing sessions will be signed out so the new access is enforced.</p></div></div>
        <section><h3>1. Application access</h3><p>Select one or both applications.</p><div className="application-choice-grid">{applications.map(value=><label key={value} className={editWorkspaces.includes(value)?'selected':''}><input type="checkbox" checked={editWorkspaces.includes(value)} onChange={()=>setEditWorkspaces(toggle(editWorkspaces,value) as Workspace[])}/><span><b>{value==='LIGHTING'?'Lighting':'Automation'}</b><small>{value==='LIGHTING'?'Lighting catalogue and projects':'Automation catalogue and projects'}</small></span></label>)}</div></section>
        <section><h3>2. Project access</h3><p>{editing.role==='ADMIN'?'Choose the projects managed by this administrator.':'Choose every project this user or customer may access.'}</p><div className="access-project-grid">{projects.map(project=>{const compatible=project.workspaces.some(value=>editWorkspaces.includes(value));return <label key={project.id} className={`${editProjects.includes(project.id)?'selected':''} ${compatible?'':'incompatible'}`}><input type="checkbox" disabled={!compatible} checked={editProjects.includes(project.id)} onChange={()=>setEditProjects(toggle(editProjects,project.id))}/><span><b>{project.name}</b><small>{project.workspaces.join(' + ')}</small></span></label>})}</div></section>
        {editing.role==='USER'&&<section><h3>3. Permissions</h3><p>Start with view access and enable only the actions this person needs.</p><div className="permission-options managed-permissions">{permissionOptions.map(([value,label])=><label key={value}><input type="checkbox" checked={editPermissions.includes(value)} onChange={()=>setEditPermissions(toggle(editPermissions,value))}/><span><b>{label}</b><small>{value}</small></span></label>)}</div></section>}
      </div>}
    </Modal>
  </>
}
