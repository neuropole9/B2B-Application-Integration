import type {Product,Workspace,User} from '../types'

export const applicationPath=(workspace:Workspace,isInternal:boolean)=>`/app/${workspace.toLowerCase()}/${isInternal?'dashboard':'projects'}`
export const productsForApplication=(products:Product[],workspace:Workspace)=>products.filter(product=>product.workspace===workspace)
export const reportUrl=(path:string,workspace:Workspace,download=false)=>`${path}${path.includes('?')?'&':'?'}workspace=${workspace}${download?'&download=true':''}`
export const shouldDiscardApplicationState=(current:Workspace,next:Workspace)=>current!==next

export const isInternalUser=(user:Pick<User,'role'>)=>['ADMIN','SUPER_ADMIN','SALES_MANAGER','SALES_EXECUTIVE','DESIGNER','ENGINEER','ACCOUNTS','WAREHOUSE','DISPATCH','SERVICE','RMA'].includes(user.role)
export const accountAllowsWorkspace=(user:Pick<User,'workspaces'>,workspace:string)=>
  ['lighting','automation'].includes(workspace)&&user.workspaces.includes(workspace.toUpperCase() as Workspace)
export function accountLanding(user:User){
  const workspace=(user.workspaces.find(w=>w==='LIGHTING'||w==='AUTOMATION')||'LIGHTING').toLowerCase()
  return `/app/${workspace}/${user.must_change_password?'change-password':isInternalUser(user)?'dashboard':'projects'}`
}
export const projectCan=(permissions:string[]|undefined,permission:string)=>Boolean(permissions?.includes('*')||permissions?.includes(permission))
