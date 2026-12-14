import React, {useEffect, useMemo, useState} from 'react';
import {useAuth} from '../../b2bSession';
import {ClipboardList,Package,Plus,Trash2,ArrowLeft,ArrowRight,Download,Eye,Layers,House,FileText,Search,CheckCircle2,Save,Settings2,X,Edit3,RefreshCw,ShoppingCart} from 'lucide-react';

const API=(import.meta.env.VITE_API_URL||'http://127.0.0.1:8002').replace(/\/$/,'');
type Product={id:string;name:string;category:string;modules:string;srp:number;description:string;series:string;source_page:number;image_url?:string};
type Board={id:string;product_id:string;module?:string;quantity:number;finish:string;label:string;button_finish?:string;button_style?:string;reflector?:string;button_force?:string;plug_color?:string;notes?:string;unit_price?:number;discount_percent?:number};
type Sensor={id:string;product_id?:string;name:string;quantity:number;notes:string;unit_price?:number;discount_percent?:number};
type Room={id:string;name:string;boards:Board[];sensors?:Sensor[];parent_room_id?:string};
type Floor={id:string;name:string;rooms:Room[]};
type Item={product_id:string;quantity:number;unit_price:number;discount_percent:number;finish:string};
type Inquiry={id?:string;project_id?:number|null;customer:Record<string,string>;floors:Floor[];items:Item[];terms:{discount_amount:number;tax_percent:number;gst_enabled?:boolean;shipping:number;notes:string;selected_terms?:string[];custom_terms?:string[];bank_details?:Record<string,string>;signature_uploaded?:boolean};status:string;created_at?:string;updated_at?:string;created_by?:string|null;created_by_name?:string|null;created_by_email?:string|null};
type TermOption={id:string;title:string;text:string};
type TermsCatalog={terms:TermOption[];bank:Record<string,string>};
type Calc={boq_lines?:{source?:string;board_id?:string;floor?:string;room?:string;product_id:string;name:string;modules:string;quantity:number;unit_price:number;discount_percent:number;finish:string;total:number}[];lines:{source?:string;board_id?:string;floor?:string;room?:string;product_id:string;name:string;modules:string;quantity:number;unit_price:number;discount_percent:number;finish:string;total:number}[];subtotal:number;discount_amount:number;gst_enabled:boolean;tax_amount:number;shipping:number;total:number;tax_percent:number};

function DashboardAnalytics({inquiries}:{inquiries:Inquiry[]}){
 const statuses=[{name:'Draft',color:'#9aa8a0'},{name:'Pending',color:'#e2a64b'},{name:'Completed',color:'#13865b'}];
 const counts=statuses.map(item=>({...item,count:inquiries.filter(i=>i.status===item.name).length}));
 const total=counts.reduce((sum,item)=>sum+item.count,0);
 const radius=56, circumference=2*Math.PI*radius;
 let offset=0;
 const segments=counts.map(item=>{
   const length=total?item.count/total*circumference:0;
   const segment={...item,length,offset};
   offset+=length;
   return segment;
 });
 const now=new Date();
 const months=Array.from({length:6},(_,index)=>{
   const date=new Date(now.getFullYear(),now.getMonth()-5+index,1);
   const count=inquiries.filter(i=>{
     if(!i.created_at)return false;
     const created=new Date(i.created_at);
     return !Number.isNaN(created.getTime())&&created.getFullYear()===date.getFullYear()&&created.getMonth()===date.getMonth();
   }).length;
   return {key:`${date.getFullYear()}-${date.getMonth()}`,label:date.toLocaleString('en-US',{month:'short'}),count};
 });
 const peak=Math.max(1,...months.map(m=>m.count));
 return <>
  <div className="analytics-grid">
   <section className="panel analytics-panel">
    <div className="analytics-heading"><div><h2>Monthly Inquiry Trends</h2></div><span className="analytics-tag">Last 6 months</span></div>
    <div className="analytics-bars" role="img" aria-label={months.map(m=>`${m.label}: ${m.count} inquiries`).join(', ')}>
     {months.map(m=><div className="analytics-month" key={m.key}><strong>{m.count}</strong><div className="analytics-bar-track"><div className="analytics-bar-fill" style={{height:`${m.count?Math.max(8,m.count/peak*100):0}%`}}/></div><span>{m.label}</span></div>)}
    </div>
   </section>
   <section className="panel analytics-panel">
    <div className="analytics-heading"><div><h2>Inquiry Status</h2></div></div>
    <div className="analytics-donut-wrap">
     <div className="analytics-donut">
      <svg viewBox="0 0 160 160" role="img" aria-label="Inquiry status distribution">
       <circle cx="80" cy="80" r={radius} fill="none" stroke="#edf2ee" strokeWidth="18"/>
       {segments.filter(item=>item.length>0).map(item=><circle key={item.name} cx="80" cy="80" r={radius} fill="none" stroke={item.color} strokeWidth="18" strokeDasharray={`${item.length} ${circumference-item.length}`} strokeDashoffset={-item.offset} transform="rotate(-90 80 80)"/>)}
      </svg>
      <div className="analytics-donut-center"><strong>{total}</strong><span>Total</span></div>
     </div>
     <div className="analytics-legend">{counts.map(item=><div key={item.name}><span className="analytics-legend-dot" style={{background:item.color}}/><span>{item.name}</span><strong>{item.count}</strong></div>)}</div>
    </div>
   </section>
  </div>

 </>;
}

const uid=()=>crypto.randomUUID();
// Move previously saved room sensors into the existing project-level items array.
// This is idempotent: migrated sensors are removed from their old rooms.
const moveRoomSensorsToProject=(source:Inquiry):Inquiry=>{
 const next=structuredClone(source);
 next.items??=[];
 for(const floor of next.floors||[])for(const room of floor.rooms||[]){
  const keep:Sensor[]=[];
  for(const sensor of room.sensors||[]){
   if(sensor.product_id){next.items.push({product_id:sensor.product_id,quantity:Math.max(1,Math.floor(Number(sensor.quantity)||1)),unit_price:Number(sensor.unit_price??2300),discount_percent:Number(sensor.discount_percent??0),finish:''});}
   else keep.push(sensor); // Retain unpriced legacy notes; never invent a sale price.
  }
  room.sensors=keep;
 }
 return next;
};
const empty=():Inquiry=>({customer:{name:'',phone:'',email:'',address:'',city:'',state:'',pincode:'',project:'',quotation_number:'',description:''},floors:[],items:[],terms:{discount_amount:0,tax_percent:18,gst_enabled:false,shipping:0,notes:'',selected_terms:['validity','delivery','advance','dispatch','balance','tax','warranty','variations','client','testing','confidentiality'],custom_terms:[]},status:'Draft'});
type TokenGetter = () => Promise<string | null>;
let activeTokenGetter: TokenGetter | null = null;
async function authenticatedFetch(path:string, init:RequestInit = {}):Promise<Response>{
 const token=await activeTokenGetter?.();        
 if(!token)throw new Error('Your B2B session is unavailable. Please sign in again.');
 const headers=new Headers(init.headers);
 headers.set('Authorization',`Bearer ${token}`);
 return fetch(`${API}${path}`,{...init,headers});
}
async function request<T>(path:string,init?:RequestInit):Promise<T>{
 const headers=new Headers(init?.headers);
 if(init?.body && !(init.body instanceof FormData) && !headers.has('Content-Type'))headers.set('Content-Type','application/json');
 const r=await authenticatedFetch(path,{...init,headers});
 if(!r.ok){let detail='Request failed';try{const body=await r.json();detail=typeof body.detail==='string'?body.detail:JSON.stringify(body.detail)}catch{}throw new Error(`${r.status}: ${detail}`)}
 return r.status===204?undefined as T:r.json();
}
const inr=(n:number)=>'₹'+Number(n||0).toLocaleString('en-IN',{minimumFractionDigits:2,maximumFractionDigits:2});
type Tab='List'|'Dashboard'|'Inquiries'|'InquiryDetails'|'Configure'|'Quotation'|'Users'|'CreateUser';
type Role='admin'|'user';
export type QuotationNavItem = {id:string; title:string; number:string; status:string};
export type QuotationView = 'overview'|'detail'|'editor'|'create' | "select-category";

type AdminUser={clerk_user_id:string;email:string;name:string;role:string;is_active:boolean};

export default function InquiryWorkspace({role, view='overview', selectedId=null, initialProjectId=null, initialProjectName='', onViewChange, onListChange, onSelectLighting, onSelectGeneral, onSelectInvoice, onSelectPingoScreens, onSelectPurchaseOrder}:{

 role:Role;
 view?:QuotationView;
 selectedId?:string|null;
 initialProjectId?:number|null;
 initialProjectName?:string;
 onViewChange?:(next:QuotationView, id?:string|null)=>void;
 onListChange?:(items:QuotationNavItem[])=>void;
 onSelectLighting?:()=>void;
 onSelectGeneral?: () => void;
 onSelectInvoice?: () => void;
 onSelectPingoScreens?: () => void;
 onSelectPurchaseOrder?: () => void;
}){
 const [adminUsers,setAdminUsers]=useState<AdminUser[]>([]);
 const [usersLoading,setUsersLoading]=useState(false);
 const [usersError,setUsersError]=useState(false);
 const [,setUsersExpanded]=useState(false);
  const [newUserName,setNewUserName]=useState('');
  const [newUserEmail,setNewUserEmail]=useState('');
  const [newUserPassword,setNewUserPassword]=useState('');
  const [newUserConfirm,setNewUserConfirm]=useState('');
  const [creatingUser,setCreatingUser]=useState(false);
  const createUser=async(e:React.FormEvent<HTMLFormElement>)=>{
   e.preventDefault();setError('');
   if(newUserPassword!==newUserConfirm){setError('Passwords do not match');return;}
   setCreatingUser(true);
   try{
    await request<AdminUser>('/api/admin/users',{method:'POST',body:JSON.stringify({name:newUserName,email:newUserEmail,password:newUserPassword})});
    setNewUserName('');setNewUserEmail('');setNewUserPassword('');setNewUserConfirm('');
    flash('User created successfully');setTab('Users');
   }catch(e){fail(e)}finally{setCreatingUser(false)}
  };

 const {getToken}=useAuth();
 const [,setInquiriesExpanded]=useState(false);
 const [selectedInquiryId,setSelectedInquiryId]=useState<string|null>(null);
 activeTokenGetter=getToken;
 const [termsCatalog,setTermsCatalog]=useState<TermsCatalog|null>(null);
 const [signatureBusy,setSignatureBusy]=useState(false);
 const [signaturePreview,setSignaturePreview]=useState<string|null>(null);
 const [signatureLoading,setSignatureLoading]=useState(false);
 const [pdfPreview,setPdfPreview]=useState<{url:string;name:string}|null>(null);
 const closePdfPreview=()=>setPdfPreview(current=>{if(current)URL.revokeObjectURL(current.url);return null});
 useEffect(()=>()=>{ /* URLs are also revoked when the viewer is closed. */ },[]);
 const [showAccessoryPicker,setShowAccessoryPicker]=useState(false);
 const [floorRoomDialog,setFloorRoomDialog]=useState<{kind:'floor'|'room';floorId?:string;entityId?:string;parentId?:string;name:string}|null>(null);
 const [activeBoardId,setActiveBoardId]=useState<string|null>(null);
 const [quotationSearch,setQuotationSearch]=useState('');
 const [quotationStatus,setQuotationStatus]=useState('All');
 const [tab,setTab]=useState<Tab>('List'),[step,setStep]=useState(0),[list,setList]=useState<Inquiry[]>([]),[data,setData]=useState<Inquiry>(empty()),[products,setProducts]=useState<Product[]>([]),[finishes,setFinishes]=useState<Record<string,[string,string][]>>({}),[loading,setLoading]=useState(true),[busy,setBusy]=useState(false),[error,setError]=useState(''),[toast,setToast]=useState(''),[,setMobile]=useState(false),[query,setQuery]=useState(''),[category,setCategory]=useState('All'),[selected,setSelected]=useState(''),[qty,setQty]=useState(1),[price,setPrice]=useState(0),[discount,setDiscount]=useState(0),[finish,setFinish]=useState(''),[calc,setCalc]=useState<Calc|null>(null);
 const flash=(s:string)=>{setToast(s);setTimeout(()=>setToast(''),3500)};
 const fail=(e:unknown)=>setError(e instanceof Error?e.message:String(e));
 useEffect(()=>{request<TermsCatalog>('/api/quotation-terms').then(setTermsCatalog).catch(fail)},[]);
 useEffect(()=>{
  let cancelled=false;
  if(!data.id || !data.terms.signature_uploaded){setSignaturePreview(null);return;}
  setSignatureLoading(true);
  authenticatedFetch(`/api/inquiries/${data.id}/signature`).then(async response=>{
   if(!response.ok)throw new Error(`Signature preview failed (${response.status})`);
   const blob=await response.blob();
   if(cancelled)return;
   setSignaturePreview(old=>{if(old)URL.revokeObjectURL(old);return URL.createObjectURL(blob)});
  }).catch(e=>{if(!cancelled)fail(e)}).finally(()=>{if(!cancelled)setSignatureLoading(false)});
  return ()=>{cancelled=true};
 },[data.id,data.terms.signature_uploaded]);
 const refresh=async()=>setList(await request<Inquiry[]>('/api/inquiries'));
 useEffect(()=>{
  onListChange?.(list.filter((v):v is Inquiry & {id:string}=>Boolean(v.id)).map(v=>({
   id:v.id,
   title:v.customer.project||v.customer.name||'Untitled quotation',
   number:v.customer.quotation_number||'No number',
   status:v.status,
  })));
 },[list,onListChange]);
 useEffect(()=>{
  if(loading)return;

  if (view === "select-category") {
  setTab("List");
  setError("");
  return;
  }

  if(view==='overview'){setTab('List');return;}
  if(view==='create'){setTab('Inquiries');setStep(0);setData({...empty(),customer:{...empty().customer,project:initialProjectName}});setError('');return;}
  if(selectedId){
   const record=list.find(v=>v.id===selectedId);
   if(record){
    // Internal editor actions can open PDF/terms tabs; do not reset those tabs.
    if(view==='editor' && data.id===selectedId && (tab==='Configure'||tab==='Quotation'||tab==='Inquiries'))return;
    setSelectedInquiryId(selectedId);
    setData(moveRoomSensorsToProject(record));
    setCalc(null);
    setTab(view==='editor'?'Configure':'InquiryDetails');
    setStep(0);
    setError('');
   }
  }
 },[view,selectedId,loading,list,initialProjectId]);
 useEffect(()=>{
  if(view !== 'create' || initialProjectId === null || !initialProjectName)return;
  setData(previous=>previous.id || previous.customer.project ? previous : ({
   ...previous,customer:{...previous.customer,project:initialProjectName}
  }));
 },[view,initialProjectId,initialProjectName]);
 const filteredQuotations=list.filter(item=>{const matchesStatus=quotationStatus==='All'||item.status===quotationStatus;const searchable=[item.customer.quotation_number,item.customer.name,item.customer.project,item.customer.email].join(' ').toLowerCase();return matchesStatus&&searchable.includes(quotationSearch.trim().toLowerCase());});
 useEffect(()=>{
  if(role!=='admin'||(tab!=='Users'&&tab!=='Dashboard'))return;
  let active=true;
  setUsersLoading(true);setUsersError(false);
  request<AdminUser[]>('/api/admin/users').then(users=>{if(active){setAdminUsers(users);setUsersError(false)}}).catch(e=>{if(active){setUsersError(true);fail(e)}}).finally(()=>{if(active)setUsersLoading(false)});
  return ()=>{active=false};
 },[role,tab]);

 useEffect(()=>{Promise.all([request<Product[]>('/api/products'),request<Record<string,[string,string][]>>('/api/finishes'),request<Inquiry[]>('/api/inquiries')]).then(([p,f,l])=>{setProducts(p);setFinishes(f);setList(l)}).catch(fail).finally(()=>setLoading(false))},[]);
 const update=(patch:Partial<Inquiry>)=>setData(old=>({...old,...patch}));
 const save=async(custom?:Inquiry):Promise<Inquiry|undefined>=>{setBusy(true);try{
  const d=moveRoomSensorsToProject(custom||data);
  const creating=!d.id;
  const postPath=creating&&initialProjectId!==null
    ? `/api/inquiries?project_id=${encodeURIComponent(String(initialProjectId))}`
    : '/api/inquiries';
  const result=await request<Inquiry>(d.id?`/api/inquiries/${d.id}`:postPath,{method:d.id?'PUT':'POST',body:JSON.stringify(d)});
  setData(result);
  // Move away from the create route before reloading the list; otherwise
  // create-view initialization can clear the newly saved quotation.
  if(creating&&result.id)onViewChange?.('editor',result.id);
  await refresh();flash('Inquiry saved');return result;
 }catch(e){fail(e);return undefined}finally{setBusy(false)}};
 const open=(v:Inquiry,at:Tab='Configure')=>{onViewChange?.('editor',v.id);setShowAccessoryPicker(false);setCalc(null);setData(moveRoomSensorsToProject(v));setTab(at);setStep(0);setError('');setMobile(false)};
 const viewInquiry=(v:Inquiry)=>{onViewChange?.('detail',v.id);setSelectedInquiryId(v.id||null);setData(moveRoomSensorsToProject(v));setTab('InquiryDetails');setMobile(false);setError('');};

 const fresh = () => { onViewChange?.("create"); setShowAccessoryPicker(false); setCalc(null); setError(""); setMobile(false); };

 const go=(v:Tab)=>{if(v==='Inquiries'){setInquiriesExpanded(old=>!old);setMobile(false);return;}if(v==='Users'){setUsersExpanded(old=>!old);setTab('Users');setMobile(false);setError('');return;}setTab(v);setMobile(false);setError('');};
 const next=async()=>{if(step===0&&!data.customer.name.trim()){setError('Customer name is required');return}const nextStatus=data.status;const saved=await save({...data,status:nextStatus});if(saved){if(step<2)setStep(step+1);else go('Quotation')}};
 const editFloors=(fn:(floors:Floor[])=>Floor[])=>setData(v=>({...v,floors:fn(structuredClone(v.floors))}));
 const openFloorDialog=(floor?:Floor)=>setFloorRoomDialog({kind:'floor',entityId:floor?.id,name:floor?.name??''});
 const openRoomDialog=(floor:Floor,room?:Room,parent?:Room)=>{
  const existing=new Set(floor.rooms.map(r=>r.name.toLowerCase()));
  let n=1;while(existing.has(`bedroom ${n}`))n++;
  setFloorRoomDialog({kind:'room',floorId:floor.id,entityId:room?.id,parentId:parent?.id,name:room?.name??(parent?'Attached Washroom':`Bedroom ${n}`)});
 };
 const applyFloorRoom=()=>{
  if(!floorRoomDialog)return;
  const name=floorRoomDialog.name.trim();
  if(!name){setError('Please enter a name');return;}
  if(name.length>80){setError('Name must be 80 characters or fewer');return;}
  const d=floorRoomDialog;
  editFloors(fs=>{
   if(d.kind==='floor'){
    if(d.entityId){const target=fs.find(f=>f.id===d.entityId);if(target)target.name=name;}
    else fs.push({id:uid(),name,rooms:[]});
   }else{
    const floor=fs.find(f=>f.id===d.floorId);
    if(floor){if(d.entityId){const room=floor.rooms.find(r=>r.id===d.entityId);if(room)room.name=name;}
    else floor.rooms.push({id:uid(),name,boards:[],sensors:[],...(d.parentId?{parent_room_id:d.parentId}:{})});}
   }
   return fs;
  });
  setFloorRoomDialog(null);setError('');
 };
 const removeFloor=(id:string)=>{const f=data.floors.find(x=>x.id===id);if(!f)return;if(!window.confirm(`Delete ${f.name} and all its rooms and boards? This cannot be undone after saving.`))return;editFloors(fs=>fs.filter(x=>x.id!==id));};
 const removeRoom=(floorId:string,roomId:string)=>{const f=data.floors.find(x=>x.id===floorId);const r=f?.rooms.find(x=>x.id===roomId);if(!r)return;if(!window.confirm(`Delete ${r.name}${f?.rooms.some(x=>x.parent_room_id===roomId)?' and its attached areas':''} and all associated boards? This cannot be undone after saving.`))return;editFloors(fs=>{const floor=fs.find(x=>x.id===floorId);if(floor)floor.rooms=floor.rooms.filter(x=>x.id!==roomId&&x.parent_room_id!==roomId);return fs;});};
 const [sensorProductId,setSensorProductId]=useState('SENSOR-01');
 const [sensorQuantity,setSensorQuantity]=useState(1);
 const sensorOptions=products.filter(p=>p.category==='Sensors'||p.category==='Sensor');
 const chosenSensor=sensorOptions.find(p=>p.id===sensorProductId)||sensorOptions[0];
 const addProjectSensor=()=>{
  if(!chosenSensor){setError('No sensor products available in catalogue');return;}
  setData(prev=>({...prev,items:[...prev.items,{product_id:chosenSensor.id,quantity:sensorQuantity,unit_price:chosenSensor.srp,discount_percent:0,finish:''}]}));
  setSensorQuantity(1);flash('Sensor added to quotation');
 };
 const updateProjectItem=(index:number,patch:Partial<Item>)=>setData(prev=>({...prev,items:prev.items.map((v,i)=>i===index?{...v,...patch}:v)}));
 const removeProjectItem=(index:number)=>setData(prev=>({...prev,items:prev.items.filter((_,i)=>i!==index)}));
 const addBoard=(fi:number,ri:number)=>{const id=uid();editFloors(fs=>{fs[fi].rooms[ri].boards.push({id,product_id:'',quantity:1,finish:'',label:''});return fs});setActiveBoardId(id)};
 const activeLocation=data.floors.flatMap((floor,fi)=>floor.rooms.flatMap((room,ri)=>room.boards.map((board,bi)=>({floor,room,board,fi,ri,bi})))).find(x=>x.board.id===activeBoardId);
 const activeProduct=products.find(p=>p.id===activeLocation?.board.product_id);
 const variantFolders:Record<string,string>={
  'LOFT-S01':'PRODUCT-001',
  'LOFT-S02':'PRODUCT-002',
  'LOFT-S03':'PRODUCT-003',
  'LOFT-S04':'PRODUCT-004',
  'LOFT-S05':'PRODUCT-005',
  'LOFT-S06':'PRODUCT-006',
  'LOFT-S07':'PRODUCT-007',
  'LOFT-S08':'PRODUCT-008',
  'LOFT-S09':'PRODUCT-009',
  'LOFT-S10':'PRODUCT-010',
  'LOFT-S11':'PRODUCT-011',
  'LOFT-S12':'PRODUCT-012',
  'LOFT-S13':'PRODUCT-013',
  'LOFT-S14':'PRODUCT-014',
  'LOFT-S15':'PRODUCT-015',
  'LOFT-S16':'PRODUCT-016',
  'LOFT-S17':'PRODUCT-017',
  'LOFT-S18':'PRODUCT-018',
  'LOFT-S19':'PRODUCT-019',
  'LOFT-S20':'PRODUCT-020',
  'LOFT-S21':'PRODUCT-021',
  'LOFT-S22':'PRODUCT-022',
  'LOFT-S23':'PRODUCT-023',
  'LOFT-S24':'PRODUCT-024',
  'LOFT-S25':'PRODUCT-025',
  'LOFT-S26':'PRODUCT-026',
  'LOFT-S27':'PRODUCT-027',
  'LOFT-S28':'PRODUCT-028',
  'LOFT-S29':'PRODUCT-029',
 };
 const variantNames=new Set(['alvis','noir','carbone','luvic','velar','argenta','auram','glaze','batman-edition','venera','fumora','ruvix','ferron','foresta','noiric','luvia','auric','aureon']);
 const activeVariantFolder=activeProduct?variantFolders[activeProduct.id]:undefined;
 const selectedVariant=(activeLocation?.board.finish||'').trim().toLowerCase().replace(/\s+/g,'-');
 const variantImageUrl=activeVariantFolder&&variantNames.has(selectedVariant)?`${API}/api/catalogue-images/variants/${activeVariantFolder}/${activeVariantFolder}__${selectedVariant}.png`:null;
 const defaultPanelImageUrl=activeProduct?.image_url?`${API}${activeProduct.image_url}`:activeVariantFolder?`${API}/api/catalogue-images/variants/${activeVariantFolder}/${activeVariantFolder}__noir.png`:null;
 const previewImageUrl=variantImageUrl||defaultPanelImageUrl;
 const available=useMemo(()=>products.filter(p=>(category==='All'||category===p.category)&&(p.name+' '+p.modules+' '+p.description).toLowerCase().includes(query.toLowerCase())),[products,category,query]);
 const picked=products.find(p=>p.id===selected);
 const pick=(p:Product)=>{setSelected(p.id);setPrice(p.srp);setQty(1);setDiscount(0);setFinish('')};
 const addProduct=()=>{if(!picked)return;update({items:[...data.items,{product_id:picked.id,quantity:qty,unit_price:price,discount_percent:discount,finish}]});flash('Product added to quotation')};
 const configuredCount=data.floors.reduce((n,f)=>n+f.rooms.reduce((m,r)=>m+r.boards.filter(b=>b.product_id).reduce((z,b)=>z+b.quantity,0),0),0);
 const patchBoardById=(id:string,patch:Partial<Board>)=>editFloors(fs=>{for(const f of fs)for(const r of f.rooms)for(const b of r.boards)if(b.id===id)Object.assign(b,patch);return fs});
 useEffect(()=>{
  if(tab!=='Quotation')return;
  let active=true;
  request<Calc>('/api/quote/preview',{method:'POST',body:JSON.stringify(data)})
   .then(result=>{if(active){setCalc(result);setError('')}})
   .catch(err=>{if(active){setCalc(null);fail(err)}});
  return ()=>{active=false};
 },[data,tab]);
 const openPdf=async(kind:'configuration'|'quotation'|'combined',mode:'preview'|'download')=>{
  const saved=await save();
  if(!saved?.id)return;
  try{
    const response=await authenticatedFetch(`/api/inquiries/${saved.id}/${kind}.pdf`);
   if(!response.ok)throw new Error(`PDF generation failed (${response.status})`);
   const blob=await response.blob();
   const url=URL.createObjectURL(new Blob([blob],{type:'application/pdf'}));
   // Use the user-entered quotation number; replace filesystem-invalid characters only.
   const quotationNumber=(saved.customer?.quotation_number||'').trim();
   const safeQuotationNumber=quotationNumber.replace(/[<>:"\/\\|?*\x00-\x1f]/g,'-').replace(/[. ]+$/g,'');
   const filename=`${safeQuotationNumber||'quotation'}.pdf`;
   if(mode==='preview'){
    setPdfPreview(old=>{if(old)URL.revokeObjectURL(old.url);return {url,name:filename}});
   }else{
    const a=document.createElement('a');a.href=url;a.download=filename;document.body.appendChild(a);a.click();a.remove();
    window.setTimeout(()=>URL.revokeObjectURL(url),60000);
   }
  }catch(e){fail(e)}
 };
 const uploadSignature=async(file:File)=>{
  if(!['image/png','image/jpeg'].includes(file.type)||file.size>2*1024*1024){setError('Please select a PNG or JPG image under 2 MB');return;}
  setSignatureBusy(true);
  try{
   const saved=await save(); if(!saved?.id)return;
   const response=await authenticatedFetch(`/api/inquiries/${saved.id}/signature`,{method:'PUT',headers:{'Content-Type':file.type},body:file});
   if(!response.ok){const err=await response.json().catch(()=>({}));throw new Error(err.detail||'Signature upload failed')}
   const newTerms={...saved.terms,signature_uploaded:true};
   const updated=await request<Inquiry>(`/api/inquiries/${saved.id}`,{method:'PUT',body:JSON.stringify({...saved,terms:newTerms})});
   setData(updated);
   if(signaturePreview)URL.revokeObjectURL(signaturePreview);
   setSignaturePreview(URL.createObjectURL(file));
   flash('Signature uploaded');
  }catch(e){fail(e)}finally{setSignatureBusy(false)}
 };
 const removeSignature=async()=>{
  if(!data.id)return;
  setSignatureBusy(true);
  try{
   const res=await authenticatedFetch(`/api/inquiries/${data.id}/signature`,{method:'DELETE'});
   if(!res.ok)throw new Error('Could not remove signature');
   const updated=await request<Inquiry>(`/api/inquiries/${data.id}`,{method:'PUT',body:JSON.stringify({...data,terms:{...data.terms,signature_uploaded:false}})});
   setData(updated);if(signaturePreview)URL.revokeObjectURL(signaturePreview);setSignaturePreview(null);flash('Signature removed');
  }catch(e){fail(e)}finally{setSignatureBusy(false)}
 };
 const exportPdf=(kind:'configuration'|'quotation'|'combined')=>openPdf(kind,'download');
 const previewPdf=(kind:'configuration'|'quotation'|'combined')=>openPdf(kind,'preview');
 const del=async(id:string)=>{if(!confirm('Delete this inquiry permanently?'))return;try{await request(`/api/inquiries/${id}`,{method:'DELETE'});await refresh();flash('Inquiry deleted')}catch(e){fail(e)}};
 const displayTab: Tab = view === 'overview' || view === 'select-category' ? 'List' : view === 'detail' ? 'InquiryDetails' : tab;
 return <div className={`quotation-workspace ${view==='create'||view==='editor'?'quotation-workspace-editor':''}`}>
  <div className="main">
    <div className="quotation-module-toolbar">
      <div className="quotation-module-heading">
        <span className="quotation-module-kicker">SALES / QUOTATIONS</span>
        
        <strong>{view === "select-category" ? "Quotations" : view === "overview" ? "Automation Quotations" : view === "create" ? "Create Automation Quotation" : view === "editor" ? "Edit Automation Quotation" : "Quotation Details"}</strong>

        
      </div>
      
      <div className="quotation-module-actions">{view === "select-category" ? null : view === "overview" ? <><button type="button" className="outline" onClick={() => onViewChange?.("select-category")}><ArrowLeft size={16}/> Back to Categories</button><button type="button" className="primary" onClick={fresh}><Plus size={16}/> Create Quotation</button></> : <button type="button" className="outline" onClick={() => { setTab("List"); onViewChange?.("overview"); }}><ArrowLeft size={16}/> Back to Automation Quotations</button>}</div>

    </div>
    <main className="content">{error&&<div className="alert"><span>{error}</span><button onClick={()=>setError('')}><X size={16}/></button></div>}{toast&&<div className="toast"><CheckCircle2 size={17}/>{toast}</div>}{loading?<p>Loading catalogue and inquiries…</p>:<>
  
{view === "select-category" && (
  <section
    aria-label="Quotation categories"
    style={{
      padding: "8px 0 28px",
      background: "transparent",
    }}
  >
    <p
      style={{
        margin: "0 0 22px",
        fontSize: 14,
        color: "#64748b",
      }}
    >
      Select a quotation category
    </p>

    <div
      style={{
        display: "grid",
        gridTemplateColumns:
          "repeat(auto-fit, minmax(min(100%, 400px), 1fr))",
        gap: 18,
      }}
    >
      {[
        {
          id: "automation",
          name: "Automation",
          description: "Smart switches and control panels",
          Icon: House,
          enabled: true,
        },
        {
          id: "lighting",
          name: "Lighting",
          description: "Lighting fixtures and product BOQ",
          Icon: Layers,
          enabled: true,
        },
        {
          id: "general",
          name: "General",
          description: "Products and services",
          Icon: ClipboardList,
          enabled: true,
        },
        {
          id: "pingo_screens",
          name: "Pingo Screens",
          description: "LED screens and display solutions",
          Icon: Package,
          enabled: true,
        },
        {
          id: "invoice",
          name: "Invoice",
          description: "Create and manage invoices",
          Icon: FileText,
          enabled: true,
        },
        {
          id: "purchase_order",
          name: "Purchase-Order",
          description: "Create and manage purchase orders",
          Icon: ShoppingCart,
          enabled: true,
        },
      ].map((option) => (
        <button
          key={option.id}
          type="button"
          disabled={!option.enabled}
          onClick={() => {
            if (!option.enabled) return;

            if (option.id === "lighting") {
              onSelectLighting?.();
            } else if (option.id === "automation") {
              onViewChange?.("overview");
            } else if (option.id === "general") {
              onSelectGeneral?.();
            } else if (option.id === "invoice") {
              onSelectInvoice?.();
            } else if (option.id === "pingo_screens") {
              onSelectPingoScreens?.();
            } else if (option.id === "purchase_order") {
              onSelectPurchaseOrder?.();
            }
          }}
          style={{
            width: "100%",
            minHeight: 185,
            padding: 24,
            background: "#ffffff",
            border: "1px solid #e1e8f2",
            borderRadius: 15,
            boxShadow: "0 2px 8px rgba(24,63,118,0.03)",
            textAlign: "left",
            display: "flex",
            flexDirection: "column",
            alignItems: "flex-start",
            gap: 14,
            fontFamily: "inherit",
            opacity: option.enabled ? 1 : 0.55,
            cursor: option.enabled ? "pointer" : "not-allowed",
          }}
        >
          <span
            style={{
              width: 46,
              height: 46,
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              background: "#edf3ff",
              color: "#2563eb",
              borderRadius: 12,
            }}
          >
            <option.Icon size={23} strokeWidth={1.8} />
          </span>

          <div>
            <strong
              style={{
                display: "block",
                fontSize: 17,
                fontWeight: 700,
                color: "#213653",
                marginBottom: 7,
              }}
            >
              {option.name}
            </strong>

            <span
              style={{
                fontSize: 13,
                color: "#64748b",
                lineHeight: 1.5,
              }}
            >
              {option.description}
            </span>
          </div>

          <span
            style={{
              marginTop: "auto",
              width: "100%",
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
              fontSize: 13,
              fontWeight: 600,
              color: option.enabled
                ? "#2563eb"
                : "#94a3b8",
            }}
          >
            {option.enabled
              ? option.id === "invoice"
                ? "Open Invoice"
                : option.id === "pingo_screens"
                  ? "Open Pingo Screens"
                  : option.id === "purchase_order"
                    ? "Open Purchase Order"
                : "Create quotation"
              : "Coming soon"}

            {option.enabled && (
              <ArrowRight size={16} />
            )}
          </span>
        </button>
      ))}
    </div>
  </section>
)}

  {displayTab === "List" && view !== "select-category" && <>

  <div className="quotation-overview-grid">
   <div className="quotation-overview-card"><span>Total quotations</span><strong>{list.length}</strong></div>
   <div className="quotation-overview-card"><span>Draft</span><strong>{list.filter(v=>v.status==='Draft').length}</strong></div>
   <div className="quotation-overview-card"><span>Pending</span><strong>{list.filter(v=>v.status==='Pending').length}</strong></div>
   <div className="quotation-overview-card"><span>Completed</span><strong>{list.filter(v=>v.status==='Completed').length}</strong></div>
  </div>
  <section className="panel quotation-directory"><div className="quotation-directory-head"><div><h2>Quotation records</h2></div><button type="button" className="outline" onClick={()=>void refresh()}><RefreshCw size={15}/> Refresh</button></div>
  <div className="quotation-directory-filters"><label className="quotation-search"><Search size={17}/><input value={quotationSearch} onChange={e=>setQuotationSearch(e.target.value)} placeholder="Search quotation number, customer or project" aria-label="Search quotations"/></label><select className="quotation-status-filter" value={quotationStatus} onChange={e=>setQuotationStatus(e.target.value)} aria-label="Filter quotation status"><option value="All">All statuses</option><option value="Draft">Draft</option><option value="Pending">Pending</option><option value="Completed">Completed</option></select></div>
  {filteredQuotations.length===0?<div className="quotation-list-empty"><FileText size={29}/><strong>{list.length===0?'No quotations yet':'No matching quotations'}</strong><p>{list.length===0?'Create a quotation to start building your customer records.':'Try another search or select a different status.'}</p>{list.length===0&&<button type="button" className="primary" onClick={fresh}><Plus size={15}/> Create first quotation</button>}</div>:<div className="quotation-list-table"><table><thead><tr><th>Quotation number</th><th>Customer / Project</th><th>Status</th>{role==='admin'&&<th>Created by</th>}<th>Actions</th></tr></thead><tbody>{filteredQuotations.map(v=><tr key={v.id}><td><span className="quotation-ref">{v.customer.quotation_number||'Not assigned'}</span></td><td><strong>{v.customer.project||v.customer.name||'Untitled'}</strong><small>{v.customer.name||''}</small></td><td><span className={`quotation-status quotation-status-${v.status.toLowerCase()}`}>{v.status}</span></td>{role==='admin'&&<td><strong>{v.created_by_name||'Unknown / legacy user'}</strong><small>{v.created_by_email||''}</small></td>}<td><div className="quotation-list-actions"><button className="outline" onClick={()=>viewInquiry(v)}><Eye size={14}/> View</button><button className="primary" onClick={()=>open(v)}><Edit3 size={14}/> Edit quotation</button></div></td></tr>)}</tbody></table></div>}
  <div className="quotation-directory-footer">Showing {filteredQuotations.length} of {list.length} quotations</div></section></>}
 {displayTab==='Dashboard'&&<><div className="page-heading"><div><div className="eyebrow">OVERVIEW</div><h1>{role==='admin'?'Admin Dashboard':'User Dashboard'}</h1><p>{role==='admin'?'Manage all inquiries and quotations.':'Manage your inquiries and quotations.'}</p></div><button className="primary" onClick={fresh}><Plus size={17}/> New inquiry</button></div><div className="stats"><div className="stat"><span>{role==='admin'?'Total inquiries':'My inquiries'}</span><strong>{list.length}</strong><small>{role==='admin'?'All projects':'Your projects'}</small></div><div className="stat"><span>Pending</span><strong>{list.filter(x=>x.status==='Pending').length}</strong><small>In progress</small></div><div className="stat"><span>Completed</span><strong>{list.filter(x=>x.status==='Completed').length}</strong><small>Finished inquiries</small></div><div className="stat"><span>Draft</span><strong>{list.filter(x=>x.status==='Draft').length}</strong><small>Awaiting configuration</small></div>{role==='admin'&&<div className="stat"><span>Total Users</span><strong>{usersLoading?'…':usersError?'—':adminUsers.length}</strong><small>{usersError?'Unable to load users':'Registered accounts'}</small></div>}</div><DashboardAnalytics inquiries={list}/><section className="panel"><div className="panelhead"><h2>Recent inquiries</h2><button className="text-btn" onClick={()=>setInquiriesExpanded(true)}>View all <ArrowRight size={15}/></button></div>{!list.length?<div className="empty"><ClipboardList size={35}/><h3>No inquiries yet</h3><p>Create your first customer inquiry to begin.</p><button className="primary" onClick={fresh}>Create inquiry</button></div>:<div className="tablewrap"><table><thead><tr><th>Customer / Project</th><th>Status</th><th>Rooms</th><th>Last modified</th><th></th></tr></thead><tbody>{list.slice(0,8).map(v=><tr key={v.id}><td><strong>{v.customer.name||'Untitled'}</strong><small>{v.customer.project||v.customer.city||'—'}</small></td><td><span className="status">{v.status}</span></td><td>{v.floors.reduce((n,f)=>n+f.rooms.length,0)}</td><td>{v.updated_at?.slice(0,10)}</td><td><button className="mini" onClick={()=>viewInquiry(v)}>Open <ArrowRight size={14}/></button></td></tr>)}</tbody></table></div>}</section></>}
 {displayTab==='InquiryDetails'&&(()=>{const v=list.find(x=>x.id===selectedInquiryId);if(!v)return <section className="panel padded"><h2>Inquiry not found</h2><p>This inquiry may have been deleted.</p><button className="outline" onClick={()=>setTab('List')}>Dashboard</button></section>;return <><div className="page-heading"><div><div className="eyebrow">INQUIRY DETAILS</div><h1>{v.customer.project||v.customer.name||'Untitled inquiry'}</h1><p>Customer and project information</p></div><span className="status">{v.status}</span></div><section className="panel padded"><div className="formgrid"><div><strong>Customer</strong><p>{v.customer.name||'—'}</p></div><div><strong>Phone</strong><p>{v.customer.phone||'—'}</p></div><div><strong>Email</strong><p>{v.customer.email||'—'}</p></div><div><strong>Location</strong><p>{[v.customer.address,v.customer.city,v.customer.state].filter(Boolean).join(', ')||'—'}</p></div><div><strong>Floors</strong><p>{v.floors.length}</p></div><div><strong>Rooms</strong><p>{v.floors.reduce((n,f)=>n+f.rooms.length,0)}</p></div><div><strong>Status</strong><div style={{display:'flex',gap:8,alignItems:'center',flexWrap:'wrap',marginTop:8}}><select aria-label="Inquiry status" value={data.status} onChange={e=>setData(old=>({...old,status:e.target.value}))}><option value="Draft">Draft</option><option value="Pending">Pending</option><option value="Completed">Completed</option></select><button className="mini" type="button" disabled={busy||data.status===v.status} onClick={async()=>{const saved=await save({...data,status:data.status});if(saved){setSelectedInquiryId(saved.id||null)}}}>Save status</button></div></div><div><strong>Updated</strong><p>{v.updated_at?.slice(0,10)||'—'}</p></div></div><div className="inline" style={{marginTop:24}}><button className="primary" onClick={()=>open(v,'Configure')}>Configure inquiry <ArrowRight size={15}/></button><button className="outline" onClick={()=>open(v,'Quotation')}>Quotation <FileText size={15}/></button><button className="outline" onClick={()=>open(v,'Inquiries')}>Edit customer details <Edit3 size={15}/></button></div></section></>})()}
 {role==='admin'&&displayTab==='CreateUser'&&<><div className="page-heading"><div><div className="eyebrow">ADMINISTRATION</div><h1>Create user</h1><p>Create a login account with an email address and password.</p></div></div><section className="panel padded" style={{maxWidth:720}}><form onSubmit={createUser}><div className="formgrid"><label>Full name<input required maxLength={120} autoComplete="off" value={newUserName} onChange={e=>setNewUserName(e.target.value)}/></label><label>Email address<input required type="email" maxLength={254} autoComplete="off" value={newUserEmail} onChange={e=>setNewUserEmail(e.target.value)}/></label><label>Password<input required type="password" minLength={8} maxLength={128} autoComplete="new-password" value={newUserPassword} onChange={e=>setNewUserPassword(e.target.value)}/></label><label>Confirm password<input required type="password" minLength={8} maxLength={128} autoComplete="new-password" value={newUserConfirm} onChange={e=>setNewUserConfirm(e.target.value)}/></label></div><p>Role: User. Share the initial password securely and ask the user to change it after signing in.</p><div className="inline" style={{marginTop:20}}><button className="primary" type="submit" disabled={creatingUser}>{creatingUser?'Creating…':'Create user'}</button><button className="outline" type="button" onClick={()=>setTab('Users')}>Cancel</button></div></form></section></>}
 {role==='admin'&&displayTab==='Users'&&<><div className="page-heading"><div><div className="eyebrow">ADMINISTRATION</div><h1>Application users</h1><p>Users registered in the application database.</p></div></div><section className="panel"><div className="panelhead"><h2>Users ({adminUsers.length})</h2></div>{usersLoading?<p style={{padding:24}}>Loading users…</p>:<div className="tablewrap"><table><thead><tr><th>Name</th><th>Email</th><th>Role</th><th>Status</th></tr></thead><tbody>{adminUsers.map(u=><tr key={u.clerk_user_id}><td>{u.name||'—'}</td><td>{u.email||'—'}</td><td>{u.role}</td><td>{u.is_active?'Active':'Disabled'}</td></tr>)}</tbody></table>{!adminUsers.length&&<div className="empty compact">No application users found.</div>}</div>}</section></>}
 {displayTab==='Inquiries'&&<>
  <div className="page-heading inquiry-heading">
    <div><div className="eyebrow">PROJECT BUILDER · STEP 1 OF 5</div><h1>Client & project details</h1></div>
    <button className="outline" onClick={()=>{setData(empty());setStep(0);setError('')}}><Plus size={16}/> New inquiry</button>
  </div>
  <div className="inquiry-progress" aria-label="Project workflow">
    {['Client details','Floors & rooms','Boards','Review','Quotation'].map((label,i)=><div key={label} className={'inquiry-stage '+(i===0?'current':'')}><span>{i+1}</span><small>{label}</small></div>)}
  </div>
  <section className="panel inquiry-panel">
    <div className="inquiry-intro"><span className="circle-icon"><ClipboardList size={21}/></span><div><h2>New customer inquiry</h2></div><span className="inquiry-draft">{data.id?'Saved inquiry':'New draft'}</span></div>
    <div className="inquiry-section"><div className="inquiry-section-head"><span className="inquiry-section-number">01</span><div><h3>Project information</h3></div></div>
      <div className="formgrid inquiry-formgrid">
        <label><span>Project name</span><input autoComplete="off" value={data.customer.project||''} onChange={e=>update({customer:{...data.customer,project:e.target.value}})} placeholder="e.g. Private Residence"/></label>
        <label><span>Quotation Number</span><input autoComplete="off" value={data.customer.quotation_number||''} onChange={e=>update({customer:{...data.customer,quotation_number:e.target.value}})} placeholder="e.g. ANIPL/AUTO/2026/001"/></label>
        <label><span>Client name *</span><input required autoComplete="name" value={data.customer.name||''} onChange={e=>update({customer:{...data.customer,name:e.target.value}})} placeholder="Enter customer name"/></label>
      </div>
    </div>
    <div className="inquiry-section"><div className="inquiry-section-head"><span className="inquiry-section-number">02</span><div><h3>Contact information</h3></div></div>
      <div className="formgrid inquiry-formgrid">
        <label><span>Mobile number</span><input inputMode="numeric" autoComplete="tel" maxLength={10} value={data.customer.phone||''} onChange={e=>update({customer:{...data.customer,phone:e.target.value.replace(/\D/g,'').slice(0,10)}})} placeholder="10-digit mobile number"/></label>
        <label><span>Email address</span><input type="email" autoComplete="email" value={data.customer.email||''} onChange={e=>update({customer:{...data.customer,email:e.target.value}})} placeholder="customer@example.com"/></label>
      </div>
    </div>
    <div className="inquiry-section"><div className="inquiry-section-head"><span className="inquiry-section-number">03</span><div><h3>Project site</h3></div></div>
      <div className="formgrid inquiry-formgrid">
        <label className="wide"><span>Site address</span><input autoComplete="street-address" value={data.customer.address||''} onChange={e=>update({customer:{...data.customer,address:e.target.value}})} placeholder="Building / flat number, street and area"/></label>
        <label><span>City</span><input value={data.customer.city||''} onChange={e=>update({customer:{...data.customer,city:e.target.value}})} placeholder="City"/></label>
        <label><span>State</span><input value={data.customer.state||''} onChange={e=>update({customer:{...data.customer,state:e.target.value}})} placeholder="State"/></label>
        <label><span>PIN code</span><input inputMode="numeric" maxLength={6} value={data.customer.pincode||''} onChange={e=>update({customer:{...data.customer,pincode:e.target.value.replace(/\D/g,'').slice(0,6)}})} placeholder="6-digit PIN code"/></label>
        <label className="wide"><span>Project notes (optional)</span><textarea rows={3} value={data.customer.description||''} onChange={e=>update({customer:{...data.customer,description:e.target.value}})} placeholder="Any special automation requirements"/></label>
      </div>
    </div>
    <div className="footer-actions inquiry-actions">
      <span className="inquiry-save-note">You can save a draft and return to it later.</span>
      <button className="outline" disabled={busy} onClick={()=>save()}><Save size={17}/> Save draft</button>
      <button className="primary" disabled={busy} onClick={async()=>{
        if(!data.customer.name.trim()){setError('Please enter the client name before continuing.');return}
        if(data.customer.phone&&data.customer.phone.length!==10){setError('Mobile number must contain 10 digits.');return}
        if(data.customer.email&&!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(data.customer.email)){setError('Please enter a valid email address.');return}
        if(data.customer.pincode&&data.customer.pincode.length!==6){setError('PIN code must contain 6 digits.');return}
        setError('');const saved=await save();if(saved){go('Configure');setStep(1)}
      }}>Save & continue <ArrowRight size={17}/></button>
    </div>
  </section>
  <details className="panel inquiry-saved"><summary><span>Saved inquiries <strong>({list.length})</strong></span><span>Open or edit an existing project</span></summary>
    <div className="tablewrap"><table><thead><tr><th>Customer</th><th>Project</th><th>Status</th><th>Actions</th></tr></thead><tbody>{list.map(v=><tr key={v.id}><td><strong>{v.customer.name||'Untitled'}</strong><small>{v.customer.phone}</small></td><td>{v.customer.project||'—'}</td><td><span className="status">{v.status}</span></td><td><div className="inline"><button className="mini" onClick={()=>open(v,'Inquiries')}><Edit3 size={14}/> Edit</button><button className="mini" onClick={()=>open(v,'Configure')}>Configure</button><button className="mini danger" onClick={()=>v.id&&del(v.id)}><Trash2 size={14}/></button></div></td></tr>)}</tbody></table>{!list.length&&<div className="empty compact">No saved inquiries yet</div>}</div>
  </details>
</>}

 {displayTab==='Configure'&&<><div className="page-heading"><div><div className="eyebrow">DESIGN CONFIGURATOR</div><h1>{data.customer.project||data.customer.name||'New project'}</h1></div><button className="outline" disabled={busy} onClick={()=>save()}><Save size={16}/> Save</button></div><div className="stepper">{['Project info','Floors & rooms','Overview'].map((s,i)=><button key={s} className={'steptab '+(step===i?'selected':'')+(step>i?' completed':'')} onClick={()=>setStep(i)}><span>{step>i?<CheckCircle2 size={17}/>:i+1}</span>{s}</button>)}</div>{step===0&&<section className="panel padded"><div className="section-title"><span className="circle-icon"><House size={21}/></span><div><h2>Project information</h2><p>Confirm customer details before room configuration.</p></div></div><div className="reviewgrid">{Object.entries(data.customer).filter(([,v])=>v).map(([k,v])=><div className="reviewitem" key={k}><small>{k.replace('_',' ')}</small><strong>{v}</strong></div>)}</div><div className="footer-actions"><button type="button" className="outline" onClick={()=>{setTab('Inquiries');setError('')}}><Edit3 size={16}/> Edit details</button><button className="primary" onClick={next}>Next: Floors & rooms <ArrowRight size={16}/></button></div></section>}{step===1&&<><div className="blue-note"><Layers size={19}/> Organize modules by floor and room. Choose panel variants from the LOFT catalogue and set optional finishes and room labels.</div>{data.floors.map((floor,fi)=><section className="floor" key={floor.id}><div className="floor-head"><div className="floor-identity"><span className="circle-icon"><Layers size={19}/></span><div><h2>{floor.name}</h2><span className="counter">{floor.rooms.filter(r=>!r.parent_room_id).length} rooms · {floor.rooms.reduce((a,r)=>a+r.boards.reduce((n,b)=>n+b.quantity,0),0)} boards</span></div></div><div className="floor-tools"><button className="mini" onClick={()=>openFloorDialog(floor)}><Edit3 size={15}/> Rename</button><button className="mini danger" title="Delete floor" onClick={()=>removeFloor(floor.id)}><Trash2 size={15}/></button></div></div><div className="roomgrid">{floor.rooms.filter(r=>!r.parent_room_id||!floor.rooms.some(p=>p.id===r.parent_room_id)).map(room=>{const ri=floor.rooms.findIndex(r=>r.id===room.id);const children=floor.rooms.filter(r=>r.parent_room_id===room.id);const totalBoards=[room,...children].reduce((sum,r)=>sum+r.boards.reduce((count,b)=>count+b.quantity,0),0);return <div className="room" key={room.id} style={{minWidth:0}}>
<div className="room-head"><span className="room-symbol"><House size={18}/></span><strong className="room-title" style={{overflowWrap:'normal',wordBreak:'normal'}}>{room.name}</strong><span className="room-count">{totalBoards} boards</span><button className="mini room-edit" title="Rename room" aria-label={`Rename ${room.name}`} onClick={()=>openRoomDialog(floor,room)}><Edit3 size={14}/></button><button className="mini danger" title="Delete room" aria-label={`Delete ${room.name}`} onClick={()=>removeRoom(floor.id,room.id)}><Trash2 size={14}/></button></div>
<div style={{padding:'12px 13px 13px'}}><div style={{fontSize:11,fontWeight:700,color:'#65748b',marginBottom:9}}>MAIN AREA</div><div className="boardlist" style={{padding:0,gridTemplateColumns:'repeat(2,minmax(0,1fr))'}}>{room.boards.map((board,bi)=><button type="button" className="board-tile" key={board.id} onClick={()=>setActiveBoardId(board.id)}><span className="tile-chip"><Settings2 size={17}/></span><strong>{products.find(p=>p.id===board.product_id)?.modules||'New'}-B{bi+1}</strong><small>{products.find(p=>p.id===board.product_id)?.name||'Configure board'}</small></button>)}</div><button className="addboard" style={{width:'100%',margin:'10px 0 0',minHeight:46}} onClick={()=>addBoard(fi,ri)}><Plus size={17}/> Add board</button>
{children.length>0&&<div style={{marginTop:16,borderTop:'1px solid #e9edf4',paddingTop:13}}><div style={{fontSize:11,fontWeight:700,color:'#65748b',marginBottom:9}}>ATTACHED AREAS</div>{children.map(child=>{const childIndex=floor.rooms.findIndex(r=>r.id===child.id);return <div key={child.id} style={{border:'1px solid #e1e4f3',background:'#fafaff',borderRadius:11,marginBottom:10,padding:11,minWidth:0}}><div style={{display:'flex',alignItems:'center',gap:7,flexWrap:'wrap',marginBottom:9}}><strong style={{fontSize:12,flex:'1 1 120px',minWidth:0,overflowWrap:'break-word'}}>{child.name}</strong><span style={{fontSize:11,color:'#68778f',whiteSpace:'nowrap'}}>{child.boards.reduce((n,b)=>n+b.quantity,0)} boards</span><button className="mini room-edit" title={`Rename ${child.name}`} onClick={()=>openRoomDialog(floor,child)}><Edit3 size={13}/></button><button className="mini danger" title={`Delete ${child.name}`} onClick={()=>removeRoom(floor.id,child.id)}><Trash2 size={13}/></button></div><div style={{display:'grid',gap:7}}>{child.boards.map((b,bi)=><button key={b.id} type="button" onClick={()=>setActiveBoardId(b.id)} style={{display:'flex',gap:8,alignItems:'center',textAlign:'left',background:'#fff',border:'1px solid #e1e8f0',borderRadius:8,padding:'8px 9px',width:'100%',cursor:'pointer',minWidth:0}}><Settings2 size={16} color="#13996c"/><span style={{fontSize:11,minWidth:0,overflowWrap:'break-word'}}><strong>{products.find(p=>p.id===b.product_id)?.modules||'New'}-B{bi+1}</strong> · {products.find(p=>p.id===b.product_id)?.name||'Configure board'}</span></button>)}</div><button type="button" className="mini" style={{marginTop:9,width:'100%',justifyContent:'center'}} onClick={()=>addBoard(fi,childIndex)}><Plus size={14}/> Add board</button></div>})}</div>}
<button type="button" className="mini" style={{width:'100%',justifyContent:'center',marginTop:children.length?1:12}} onClick={()=>openRoomDialog(floor,undefined,room)}><Plus size={15}/> Add attached area</button></div></div>})}<button className="addroom" onClick={()=>openRoomDialog(floor)}><Plus size={18}/> Add room</button></div></section>)}<button className="addfloor" onClick={()=>openFloorDialog()}><Plus size={19}/> Add floor</button><div className="footer-actions"><button className="outline" onClick={()=>setStep(0)}><ArrowLeft size={16}/> Previous</button><button className="primary" onClick={next} disabled={busy}>Save & review <ArrowRight size={16}/></button></div></>}{step===2&&<section className="panel padded project-review"><div className="section-title"><span className="circle-icon"><CheckCircle2 size={22}/></span><div><h2>Project configuration overview</h2><p>Check every floor, room and board before preparing the quotation.</p></div></div>
 <div className="review-stats"><div><span>FLOORS</span><strong>{data.floors.length}</strong></div><div><span>ROOMS</span><strong>{data.floors.reduce((sum,f)=>sum+f.rooms.filter(r=>!r.parent_room_id).length,0)}</strong></div><div><span>BOARDS</span><strong>{data.floors.reduce((sum,f)=>sum+f.rooms.reduce((count,r)=>count+r.boards.reduce((n,b)=>n+b.quantity,0),0),0)}</strong></div></div>
 {!data.floors.length&&<div className="empty"><Layers size={34}/><h3>No floors configured</h3><p>First create a floor and add its rooms and boards.</p><button className="primary" onClick={()=>setStep(1)}>Configure floors <ArrowRight size={16}/></button></div>}
 {data.floors.map((f,fi)=><div key={f.id} className="review-floor"><div className="review-floor-header"><div><div className="review-floor-kicker">FLOOR {fi+1}</div><h3><Layers size={18}/>{f.name}</h3><p>{f.rooms.filter(r=>!r.parent_room_id).length} rooms · {f.rooms.reduce((sum,r)=>sum+r.boards.reduce((n,b)=>n+b.quantity,0),0)} boards</p></div><button type="button" className="outline" onClick={()=>setStep(1)}><Edit3 size={15}/> Edit floor</button></div>
 <div className="review-room-grid">{f.rooms.filter(r=>!r.parent_room_id||!f.rooms.some(p=>p.id===r.parent_room_id)).map(r=><div className="review-room-card" key={r.id}><div className="review-room-head"><div><strong><House size={16}/>{r.name}</strong><small>{r.boards.reduce((n,b)=>n+b.quantity,0)} boards</small></div><button type="button" className="mini" onClick={()=>setStep(1)}><Edit3 size={14}/> Edit room</button></div>
 {r.boards.length?<div className="review-board-list">{r.boards.map((b,bi)=>{const p=products.find(item=>item.id===b.product_id);return <div className="review-board-row" key={b.id}><span className={'review-board-symbol '+(p?'is-configured':'is-pending')}><Settings2 size={16}/></span><div className="review-board-copy"><strong>{p?.modules||'Board'}-B{bi+1} · {p?.name||'Product not selected'}</strong><small>Qty {b.quantity} · {b.finish||'Finish not selected'}{b.label?' · '+b.label:''}</small>{b.button_finish&&<small>Button finish: {b.button_finish}</small>}</div><button type="button" className="mini review-edit" title="Edit this board" onClick={()=>{setStep(1);setActiveBoardId(b.id)}}><Edit3 size={14}/> Edit</button></div>})}</div>:<div className="review-room-empty">No boards configured in this room.</div>}
 {f.rooms.filter(child=>child.parent_room_id===r.id).map(child=><div key={child.id} style={{margin:'10px 12px',border:'1px solid #e3e6f4',borderRadius:9,padding:'10px 12px',background:'#fafaff'}}><strong style={{fontSize:12,color:'#263957'}}>{child.name}</strong><small style={{marginLeft:8,color:'#6d7890'}}>{child.boards.reduce((n,b)=>n+b.quantity,0)} boards</small>{child.boards.map((b,bi)=>{const p=products.find(item=>item.id===b.product_id);return <div className="review-board-row" key={b.id} style={{padding:'8px 0'}}><span className="review-board-symbol"><Settings2 size={15}/></span><div className="review-board-copy"><strong>{p?.modules||'Board'}-B{bi+1} · {p?.name||'Product not selected'}</strong><small>Qty {b.quantity} · {b.finish||'Finish not selected'}</small></div><button type="button" className="mini review-edit" onClick={()=>{setStep(1);setActiveBoardId(b.id)}}><Edit3 size={14}/> Edit</button></div>})}</div>)} </div>)}</div>{f.rooms.length===0&&<div className="review-room-empty">No rooms added to this floor.</div>}</div>)}
 <div className="footer-actions"><button className="outline" onClick={()=>setStep(1)}><ArrowLeft size={16}/> Back to floors & rooms</button><button className="outline" onClick={()=>exportPdf('configuration')}><Download size={16}/> Configuration PDF</button><button className="outline" onClick={()=>exportPdf('combined')}><Download size={16}/> Combined PDF</button><button className="primary" disabled={busy} onClick={next}>Save & continue to quotation <ArrowRight size={16}/></button></div></section>}</>}
 {displayTab==='Quotation'&&<>
  <div className="page-heading"><div><div className="eyebrow">PROJECT BUILDER · PRICING</div><h1>Automatic quotation</h1></div><div className="inline"><button className="outline" disabled={busy} onClick={()=>save()}><Save size={16}/> Save draft</button><button className="outline" disabled={busy} onClick={()=>previewPdf('combined')}><Eye size={16}/> Preview PDF</button><button className="primary" disabled={busy} onClick={()=>exportPdf('combined')}><Download size={16}/> Complete PDF</button></div></div>
  {data.floors.some(f=>f.rooms.some(r=>(r.sensors||[]).some(s=>!s.product_id)))&&<div className="sensor-boq-note">Legacy free-text sensor notes are not priced. Add a catalogue sensor in Quotation → Sensors to include it in the BOQ.</div>}
  <div className="quote-flow-summary"><div><small>Selected board units</small><strong>{configuredCount}</strong></div><div><small>Configured board entries</small><strong>{data.floors.reduce((n,f)=>n+f.rooms.reduce((m,r)=>m+r.boards.filter(b=>!!b.product_id).length,0),0)}</strong></div><div><small>Additional product lines</small><strong>{data.items.length}</strong></div></div>
  <section className="panel"><div className="panelhead"><div><h2>1. Consolidated Products BOQ</h2><p className="smallnote">Same product, selected module, rate and discount are shown once with the total quantity across the project. Room assignments remain in Configure.</p></div><button className="text-btn" onClick={()=>{go('Configure');setStep(1)}}><Edit3 size={16}/> Edit room boards</button></div>
   <div className="tablewrap"><table className="quote-table"><thead><tr><th>S.No</th><th>Product</th><th>Total Qty</th><th>Unit price (₹)</th><th>Amount</th></tr></thead><tbody>
   {(calc?.boq_lines||[]).map((line,i)=><tr key={`${line.name}-${line.modules}-${line.unit_price}-${line.discount_percent}`}><td>{i+1}</td><td><strong>{line.modules ? `${line.modules} - ${line.name}` : line.name}</strong></td><td>{line.quantity}</td><td>{inr(line.unit_price)}</td><td><strong>{inr(line.total)}</strong></td></tr>)}
   </tbody></table>{!(calc?.boq_lines||[]).length&&<div className="empty compact">No configured products. Select products inside your rooms or add accessories.</div>}</div>
   <p className="smallnote">Change individual board quantities, rates or discounts in the room configuration; the consolidated BOQ updates automatically. Different module sizes, rates or discounts remain on separate rows; visual customizations do not split products.</p>
  </section>
  <section className="panel"><div className="panelhead"><div><h2>2. Additional products & accessories</h2><p className="smallnote">Optional items that do not come from the room boards.</p></div><button className="text-btn" onClick={()=>{setShowAccessoryPicker(v=>!v);setQuery('');setCategory('Accessory');setSelected('')}}><Plus size={16}/> {showAccessoryPicker?'Close selector':'Add accessory'}</button></div>
  {showAccessoryPicker&&<div className="accessory-inline-picker">
    <div className="accessory-picker-head"><div><strong>Choose an additional accessory</strong></div><button type="button" className="mini" onClick={()=>setShowAccessoryPicker(false)} aria-label="Close accessory selector"><X size={16}/></button></div>
    <div className="accessory-picker-grid">
      <div className="accessory-picker-catalogue">
        <div className="accessory-picker-filters"><div className="searchbox"><Search size={17}/><input aria-label="Search accessories" placeholder="Search accessories…" value={query} onChange={e=>setQuery(e.target.value)}/></div><select aria-label="Product category" value={category} onChange={e=>setCategory(e.target.value)}><option>Accessory</option><option>All</option><option>Switch Panel</option></select></div>
        <div className="accessory-picker-list">{available.map(p=><button type="button" key={p.id} className={'accessory-picker-product '+(selected===p.id?'is-selected':'')} onClick={()=>pick(p)}><span className="accessory-picker-thumb">{p.image_url?<img src={`${API}${p.image_url}`} alt={p.name}/>:<Package size={20}/>}</span><span className="accessory-picker-name"><strong>{p.name}</strong><small>{p.category}{p.modules?' · '+p.modules:''}</small></span><strong className="accessory-picker-price">{inr(p.srp)}</strong></button>)}{available.length===0&&<div className="empty compact">No matching products</div>}</div>
      </div>
      <div className="accessory-picker-details">{picked?<><div style={{width:"100%",height:180,display:"flex",alignItems:"center",justifyContent:"center",marginBottom:12}}>{picked.image_url?<img src={`${API}${picked.image_url}`} alt={picked.name} style={{maxWidth:"100%",maxHeight:"100%",objectFit:"contain"}}/>:<Package size={42}/>}</div><div className="accessory-selected"><small>SELECTED PRODUCT</small><strong>{picked.name}</strong><span>{inr(picked.srp)} catalogue SRP</span></div>{picked.category==='Accessory'&&<div style={{fontSize:12,lineHeight:1.6,margin:'10px 0',color:'#46546b'}}><strong>Technical specifications</strong><div style={{whiteSpace:'pre-line'}}>{picked.description?.split(';').map(s=>s.trim()).filter(Boolean).join('\n')||'Not specified in catalogue'}</div></div>}<div className="accessory-picker-fields"><label>Quantity<input type="number" min="1" step="1" value={qty} onChange={e=>setQty(Math.max(1,Math.floor(Number(e.target.value)||1)))}/></label><label>Unit rate (₹)<input type="number" min="0" value={price} onChange={e=>setPrice(Math.max(0,Number(e.target.value)||0))}/></label><label>Discount %<input type="number" min="0" max="100" value={discount} onChange={e=>setDiscount(Math.max(0,Math.min(100,Number(e.target.value)||0)))}/></label>{picked.category==='Switch Panel'&&<label>Finish<select value={finish} onChange={e=>setFinish(e.target.value)}><option value="">Not selected</option>{Object.entries(finishes).map(([g,opts])=><optgroup label={g} key={g}>{opts.map(([n])=><option key={n} value={n}>{n}</option>)}</optgroup>)}</select></label>}</div><div className="accessory-picker-total"><span>Line total</span><strong>{inr(price*qty*(1-discount/100))}</strong></div><button type="button" className="primary full" onClick={()=>{addProduct();setSelected('');setQuery('');setShowAccessoryPicker(false)}}><Plus size={16}/> Add to quotation</button></>:<div className="accessory-picker-empty"><Package size={28}/><p>Select an accessory to see its quantity and pricing options.</p></div>}</div>
    </div>
  </div>}
  <div className="tablewrap"><table className="quote-table"><thead><tr><th>Product</th><th>Qty</th><th>Unit price (₹)</th><th>Discount %</th><th>Amount</th><th></th></tr></thead><tbody>{data.items.map((item,i)=>({item,i})).filter(({item})=>!['Sensor','Sensors'].includes(products.find(p=>p.id===item.product_id)?.category||'')).map(({item,i})=><tr key={`${item.product_id}-${i}`}><td><div style={{display:"flex",alignItems:"center",gap:10}}>{products.find(p=>p.id===item.product_id)?.image_url&&<img src={`${API}${products.find(p=>p.id===item.product_id)?.image_url}`} alt="" style={{width:56,height:56,objectFit:"contain",flexShrink:0}}/>}<div><strong>{products.find(p=>p.id===item.product_id)?.name||item.product_id}</strong><small>{item.finish||'—'}</small></div></div></td><td><input type="number" min="1" value={item.quantity} onChange={e=>update({items:data.items.map((v,j)=>i===j?{...v,quantity:Math.max(1,Math.floor(Number(e.target.value)||1))}:v)})}/></td><td><input type="number" min="0" value={item.unit_price} onChange={e=>update({items:data.items.map((v,j)=>i===j?{...v,unit_price:Math.max(0,Number(e.target.value)||0)}:v)})}/></td><td><input type="number" min="0" max="100" value={item.discount_percent} onChange={e=>update({items:data.items.map((v,j)=>i===j?{...v,discount_percent:Math.max(0,Math.min(100,Number(e.target.value)||0))}:v)})}/></td><td><strong>{inr(item.unit_price*item.quantity*(1-item.discount_percent/100))}</strong></td><td><button className="mini danger" title="Remove additional product" onClick={()=>update({items:data.items.filter((_,j)=>j!==i)})}><Trash2 size={15}/></button></td></tr>)}</tbody></table>{!data.items.some(item=>!['Sensor','Sensors'].includes(products.find(p=>p.id===item.product_id)?.category||''))&&<div className="empty compact">No additional products added.</div>}</div></section>
  <section className="panel padded"><div className="section-title"><span className="circle-icon"><Package size={20}/></span><div><h2>3. Sensors</h2></div></div>
  <div className="board-modal-layout" style={{marginBottom:16}}>
   <div className="board-modal-preview">
    <div className="board-modal-image">{chosenSensor?.image_url?<img src={`${API}${chosenSensor.image_url}`} alt={chosenSensor.name}/>:<Package size={52}/>}</div>
    <h3>{chosenSensor?.name||'Select a sensor'}</h3>
    <p>Sensor catalogue image · No panel finish required</p>
   </div>
   <div className="board-modal-form">
    <h3>1. Sensor product</h3>
    <label>Sensor<select aria-label="Select sensor" value={chosenSensor?.id||''} onChange={e=>setSensorProductId(e.target.value)}>{sensorOptions.map(p=><option key={p.id} value={p.id}>{p.name} — {inr(p.srp)}</option>)}</select></label>
    <h3>2. Quantity & pricing</h3>
    <label>Quantity<input type="number" min="1" max="10000" aria-label="Sensor quantity" value={sensorQuantity} onChange={e=>setSensorQuantity(Math.max(1,Math.min(10000,Math.floor(Number(e.target.value)||1))))}/></label>
    <p><strong>Unit price:</strong> {inr(chosenSensor?.srp||0)}</p>
    <p><strong>Total:</strong> {inr((chosenSensor?.srp||0)*sensorQuantity)}</p>
    <button className="primary" type="button" onClick={addProjectSensor} disabled={!chosenSensor}><Plus size={16}/> Add sensor</button>
   </div>
  </div>
  <div className="tablewrap"><table className="quote-table"><thead><tr><th>Sensor</th><th>Qty</th><th>Unit price (₹)</th><th>Discount %</th><th>Amount</th><th></th></tr></thead><tbody>{data.items.map((item,i)=>({item,i})).filter(({item})=>['Sensor','Sensors'].includes(products.find(p=>p.id===item.product_id)?.category||'')).map(({item,i})=><tr key={`${item.product_id}-${i}`}><td><div style={{display:'flex',alignItems:'center',gap:12}}>{products.find(p=>p.id===item.product_id)?.image_url&&<img src={`${API}${products.find(p=>p.id===item.product_id)?.image_url}`} alt={products.find(p=>p.id===item.product_id)?.name||'Sensor'} style={{width:58,height:58,objectFit:'contain',flexShrink:0}}/>}<strong>{products.find(p=>p.id===item.product_id)?.name||item.product_id}</strong></div></td><td><input type="number" min="1" value={item.quantity} onChange={e=>updateProjectItem(i,{quantity:Math.max(1,Math.floor(Number(e.target.value)||1))})}/></td><td><input type="number" min="0" value={item.unit_price} onChange={e=>updateProjectItem(i,{unit_price:Math.max(0,Number(e.target.value)||0)})}/></td><td><input type="number" min="0" max="100" value={item.discount_percent} onChange={e=>updateProjectItem(i,{discount_percent:Math.max(0,Math.min(100,Number(e.target.value)||0))})}/></td><td><strong>{inr(item.unit_price*item.quantity*(1-item.discount_percent/100))}</strong></td><td><button className="mini danger" title="Remove sensor" onClick={()=>removeProjectItem(i)}><Trash2 size={15}/></button></td></tr>)}</tbody></table></div>
  </section>
  <div className="quote-bottom"><section className="panel padded"><h2>4. Commercial settings</h2><div className="formgrid"><label><span>Overall discount (₹)</span><input type="number" min="0" step="0.01" value={data.terms.discount_amount??0} onChange={e=>update({terms:{...data.terms,discount_amount:Math.max(0,Number(e.target.value)||0)}})}/></label><label style={{display:"flex",alignItems:"center",gap:10}}><input type="checkbox" checked={data.terms.gst_enabled===true} onChange={e=>update({terms:{...data.terms,gst_enabled:e.target.checked,tax_percent:18}})} style={{width:18,height:18,flexShrink:0}}/><span>Enable GST (18%)</span></label><label><span>Shipping / forwarding (₹)</span><input type="number" min="0" value={data.terms.shipping} onChange={e=>update({terms:{...data.terms,shipping:Math.max(0,Number(e.target.value)||0)}})}/></label><div><span style={{display:'block',fontSize:12,fontWeight:600,marginBottom:9}}>Inquiry status (automatic)</span><span className="status" aria-label="Current inquiry status">{data.status}</span><small style={{display:'block',marginTop:8,color:'#65748b'}}>Save quotation to mark this inquiry as Quoted.</small></div><label className="wide"><span>Quotation notes</span><textarea rows={3} value={data.terms.notes} onChange={e=>update({terms:{...data.terms,notes:e.target.value}})}/></label></div><p className="smallnote">Catalogue SRP excludes taxes and forwarding. GST is included only when enabled.</p></section>
  <section className="panel padded totals"><h2>5. Quotation totals</h2><div><span>Subtotal</span><strong>{inr(calc?.subtotal??0)}</strong></div>{(calc?.discount_amount??0)>0&&<div><span>Discount</span><strong>−{inr(calc?.discount_amount??0)}</strong></div>}{calc?.gst_enabled===true&&<div><span>GST (18%)</span><strong>{inr(calc.tax_amount)}</strong></div>}{(calc?.shipping??0)>0&&<div><span>Shipping</span><strong>{inr(calc?.shipping??0)}</strong></div>}<div className="grand"><span>TOTAL AMOUNT</span><strong>{inr(calc?.total??0)}</strong></div><button className="primary full" disabled={busy} onClick={async()=>{const saved=await save({...data,status:['Ordered','Closed'].includes(data.status)?data.status:'Quoted'});if(saved)flash('Quotation saved as '+saved.status)}}><CheckCircle2 size={16}/> Save quotation</button><button className="outline full" disabled={busy} onClick={()=>previewPdf('combined')}><Eye size={16}/> Preview Complete PDF</button><button className="outline full" disabled={busy} onClick={()=>exportPdf('combined')}><Download size={16}/> Complete PDF (Boards + Prices)</button><button className="outline full" onClick={()=>exportPdf('quotation')}><Download size={16}/> Pricing-only PDF</button></section></div>
 <section className="panel padded terms-editor"><div className="panelhead"><div><h2>6. Terms & Conditions</h2><p className="smallnote">Choose the clauses included after the commercial quotation. Changes are saved with this inquiry.</p></div><div className="inline"><button className="outline" type="button" onClick={()=>update({terms:{...data.terms,selected_terms:termsCatalog?.terms.map(t=>t.id)||[]}})}>Select all</button><button className="outline" type="button" onClick={()=>update({terms:{...data.terms,selected_terms:[]}})}>Clear all</button></div></div><div className="terms-list">{termsCatalog?.terms.map(term=>{const ids=data.terms.selected_terms??termsCatalog.terms.filter(t=>t.id!=='amc').map(t=>t.id);return <label className="term-choice" key={term.id}><input type="checkbox" checked={ids.includes(term.id)} onChange={e=>update({terms:{...data.terms,selected_terms:e.target.checked?[...ids,term.id]:ids.filter(id=>id!==term.id)}})}/><span>{term.text}</span></label>})}</div><h3>Custom conditions</h3>{(data.terms.custom_terms||[]).map((value,i)=><div className="custom-term-row" key={i}><textarea rows={2} value={value} maxLength={1500} onChange={e=>update({terms:{...data.terms,custom_terms:(data.terms.custom_terms||[]).map((v,j)=>i===j?e.target.value:v)}})}/><button className="mini danger" type="button" onClick={()=>update({terms:{...data.terms,custom_terms:(data.terms.custom_terms||[]).filter((_,j)=>i!==j)}})}><Trash2 size={15}/></button></div>)}<button type="button" className="outline" onClick={()=>update({terms:{...data.terms,custom_terms:[...(data.terms.custom_terms||[]),'']}})}><Plus size={15}/> Add custom condition</button></section>
 <section className="panel padded terms-editor"><h2>7. Bank Details & Signature</h2><p className="smallnote">Review the bank account before issuing a quotation. The uploaded signature appears above Authorized Signatory. Upload only with the signatory’s permission.</p><div className="formgrid">{([['account_name','Account name'],['account_number','Account number'],['ifsc','IFSC code'],['branch','Branch']] as const).map(([key,label])=><label key={key}><span>{label}</span><input value={data.terms.bank_details?.[key]??termsCatalog?.bank?.[key]??''} onChange={e=>update({terms:{...data.terms,bank_details:{...(termsCatalog?.bank||{}),...(data.terms.bank_details||{}),[key]:e.target.value}}})}/></label>)}</div><div className="signature-upload"><label><span>Authorized signature (PNG or JPG, max 2 MB)</span><input type="file" accept="image/png,image/jpeg" disabled={signatureBusy} onChange={e=>{const f=e.target.files?.[0];if(f)void uploadSignature(f);e.currentTarget.value=''}}/></label>{signatureLoading&&<p>Loading signature…</p>}{signaturePreview&&<div className="signature-preview"><img alt="Uploaded signature" src={signaturePreview||''}/><button type="button" className="outline" disabled={signatureBusy} onClick={removeSignature}>Remove signature</button></div>}</div><div className="inline"><button className="primary" type="button" disabled={busy} onClick={()=>save()}><Save size={16}/> Save terms & bank details</button><button className="outline" type="button" disabled={busy} onClick={()=>previewPdf('combined')}><Eye size={16}/> Preview complete PDF</button></div></section>
 </>}
 {displayTab==='Quotation'&&<div className="workflow-bottom-nav"><button className="outline" onClick={()=>{setShowAccessoryPicker(false);setTab('Configure');setStep(2)}}><ArrowLeft size={16}/> Back to configuration overview</button></div>}
 {displayTab==='Inquiries'&&<div className="workflow-bottom-nav"><button className="outline" onClick={()=>{setTab('List');onViewChange?.('overview')}}><ArrowLeft size={16}/> Back to all quotations</button></div>}
 </>}</main>{floorRoomDialog&&<div className="fr-dialog-backdrop" onMouseDown={e=>{if(e.target===e.currentTarget)setFloorRoomDialog(null)}}><section className="fr-dialog" role="dialog" aria-modal="true" aria-labelledby="fr-dialog-title"><div className="fr-dialog-header"><div><div className="eyebrow">PROJECT STRUCTURE</div><h2 id="fr-dialog-title">{floorRoomDialog.entityId?'Rename':'Add'} {floorRoomDialog.kind==='floor'?'floor':floorRoomDialog.parentId?'sub-room':'room'}</h2></div><button className="mini" title="Close" onClick={()=>setFloorRoomDialog(null)}><X size={17}/></button></div><form onSubmit={e=>{e.preventDefault();applyFloorRoom()}}><label htmlFor="fr-name">{floorRoomDialog.kind==='floor'?'Floor':'Room'} name</label><input id="fr-name" autoFocus maxLength={80} placeholder={floorRoomDialog.kind==='floor'?'e.g. Ground Floor':'e.g. Living Room'} value={floorRoomDialog.name} onChange={e=>setFloorRoomDialog(d=>d?{...d,name:e.target.value}:null)}/><p className="fr-hint">{floorRoomDialog.kind==='floor'?'Add the building levels in order. Each floor can contain multiple rooms.':floorRoomDialog.parentId?'This attached area belongs to its parent room and has its own boards.':'Rooms are organized under their selected floor. You can add attached sub-rooms later.'}</p><div className="fr-dialog-actions"><button type="button" className="outline" onClick={()=>setFloorRoomDialog(null)}>Cancel</button><button type="submit" className="primary" disabled={!floorRoomDialog.name.trim()}><CheckCircle2 size={16}/> {floorRoomDialog.entityId?'Save name':'Add '+floorRoomDialog.kind}</button></div></form></section></div>}{pdfPreview&&<div className="pdf-preview-backdrop" role="presentation" onMouseDown={e=>{if(e.target===e.currentTarget)closePdfPreview()}}><section className="pdf-preview-dialog" role="dialog" aria-modal="true" aria-label="PDF preview"><div className="pdf-preview-header"><div><strong>PDF Preview</strong><small>{pdfPreview.name}</small></div><div className="pdf-preview-actions"><a className="outline" href={pdfPreview.url} download={pdfPreview.name}><Download size={16}/> Download</a><button type="button" className="outline" onClick={closePdfPreview}><X size={17}/> Close</button></div></div><iframe title="Generated quotation PDF" src={`${pdfPreview.url}#toolbar=1&navpanes=0`} className="pdf-preview-frame"/></section></div>}{displayTab==='Configure'&&activeLocation&&<div className="board-modal-backdrop" role="presentation" onMouseDown={e=>{if(e.target===e.currentTarget)setActiveBoardId(null)}}><section className="board-modal" role="dialog" aria-modal="true" aria-label="Board configuration"><div className="board-modal-header"><div><small>{activeLocation.floor.name} / {activeLocation.room.parent_room_id?`${activeLocation.floor.rooms.find(r=>r.id===activeLocation.room.parent_room_id)?.name||'Room'} / `:''}{activeLocation.room.name}</small><h2>Configure Board {activeLocation.bi+1}</h2></div><button type="button" className="outline" onClick={()=>setActiveBoardId(null)}><X size={17}/> Close</button></div><div className="board-modal-layout"><div className="board-modal-preview"><div className="board-modal-image">{activeProduct?(previewImageUrl?<img key={previewImageUrl} src={previewImageUrl} alt={`${activeProduct.name}${activeLocation.board.finish?' in '+activeLocation.board.finish:' default preview'}`} onError={e=>{if(variantImageUrl&&defaultPanelImageUrl&&variantImageUrl!==defaultPanelImageUrl){e.currentTarget.src=defaultPanelImageUrl}else{e.currentTarget.style.display='none'}}}/>:<span>Product image unavailable</span>):<Settings2 size={60}/>}</div><h3>{activeProduct?.name||'Select a panel to see its catalogue image'}</h3><p>{activeVariantFolder?`${activeVariantFolder}: default image appears until you select a panel finish.`:'Catalogue reference image.'}</p></div><div className="board-modal-form"><h3>1. Module & product variant</h3><label>Panel product<select value={activeLocation.board.product_id} onChange={e=>patchBoardById(activeLocation.board.id,{product_id:e.target.value,module:''})}><option value="">Select panel variant</option>{products.filter(p=>p.category==='Switch Panel').map(p=><option key={p.id} value={p.id}>{p.modules} · {p.name}</option>)}</select></label>{activeProduct && /6\s*&\s*8/i.test(activeProduct.modules) && <label>Selected module size<select value={activeLocation.board.module||''} onChange={e=>patchBoardById(activeLocation.board.id,{module:e.target.value})}><option value="">6&8M — not specified</option><option value="6M">6M</option><option value="8M">8M</option></select></label>}<div className="board-modal-fields"><label>Quantity<input type="number" min="1" step="1" value={activeLocation.board.quantity} onChange={e=>patchBoardById(activeLocation.board.id,{quantity:Math.max(1,Math.floor(Number(e.target.value)||1))})}/></label><label>Board label<input value={activeLocation.board.label} placeholder="e.g. Entrance" onChange={e=>patchBoardById(activeLocation.board.id,{label:e.target.value})}/></label></div><h3>2. Panel & button finishes</h3><div className="board-modal-fields">{(['finish','button_finish'] as const).map((key)=><label key={key}>{key==='finish'?'Panel finish':'Button finish'}<select value={activeLocation.board[key]||''} onChange={e=>patchBoardById(activeLocation.board.id,{[key]:e.target.value})}><option value="">Not selected</option>{Object.entries(finishes).map(([g,opts])=><optgroup label={g} key={g}>{opts.map(([n])=><option key={n} value={n}>{n}</option>)}</optgroup>)}</select></label>)}</div><h3>3. Appearance & controls</h3><div className="board-modal-fields"><label>Button style<select value={activeLocation.board.button_style||''} onChange={e=>patchBoardById(activeLocation.board.id,{button_style:e.target.value})}><option value="">Not selected</option>{['Icon with Backlight','Icon without Backlight','Text with Backlight','Text without Backlight','Custom engraving'].map(v=><option key={v}>{v}</option>)}</select></label><label>Reflector<select value={activeLocation.board.reflector||''} onChange={e=>patchBoardById(activeLocation.board.id,{reflector:e.target.value})}><option value="">Not selected</option>{['White','Black','Other / confirm'].map(v=><option key={v}>{v}</option>)}</select></label><label>Button force<select value={activeLocation.board.button_force||''} onChange={e=>patchBoardById(activeLocation.board.id,{button_force:e.target.value})}><option value="">Not selected</option>{['Soft','Normal','Hard'].map(v=><option key={v}>{v}</option>)}</select></label><label>Plug colour<input value={activeLocation.board.plug_color||''} onChange={e=>patchBoardById(activeLocation.board.id,{plug_color:e.target.value})} placeholder="e.g. Brass"/></label></div><label>Notes<input value={activeLocation.board.notes||''} onChange={e=>patchBoardById(activeLocation.board.id,{notes:e.target.value})} placeholder="Custom requests"/></label></div></div><div className="board-modal-actions"><button type="button" className="mini danger" onClick={()=>{if(!window.confirm('Remove this board?'))return;editFloors(fs=>{fs[activeLocation.fi].rooms[activeLocation.ri].boards.splice(activeLocation.bi,1);return fs});setActiveBoardId(null)}}><Trash2 size={15}/> Remove board</button><button type="button" className="outline" onClick={()=>setActiveBoardId(null)}>Back to rooms</button><button type="button" className="primary" disabled={busy} onClick={async()=>{const result=await save();if(result)setActiveBoardId(null)}}><Save size={16}/> Save board</button></div></section></div>}</div></div>
}


// Clerk authentication entry point.
