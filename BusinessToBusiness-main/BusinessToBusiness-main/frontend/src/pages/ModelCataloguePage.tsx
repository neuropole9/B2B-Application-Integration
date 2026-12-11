import type {ProductFamily} from '../types'
import {familyChoices} from '../features/catalogue/families'
import {useEffect,useState} from 'react'
import {Link,useNavigate,useParams,useSearchParams} from 'react-router-dom'
import {api} from '../api/client'
import {useAuth} from '../app/AuthContext'
import {Button,Card,Empty,Notice,PageTitle,Status,ProductImage,money} from '../components/UI'
import {AuthenticatedImage} from '../components/AuthenticatedImage'
import QuickCreate from '../features/catalogue/QuickCreate'
import type {Model,Attribute} from '../features/catalogue/types'

export default function ModelCataloguePage({familyId}:{familyId?:string}={}){
  const {workspace='lighting'}=useParams(),{user}=useAuth(),nav=useNavigate(),[search,setSearch]=useSearchParams()
  const [models,setModels]=useState<Model[]>([]),[families,setFamilies]=useState<{id:string;name:string}[]>([])
  const [query,setQuery]=useState(''),[page,setPage]=useState(1),[pages,setPages]=useState(1),[total,setTotal]=useState(0)
  const [familyContext,setFamilyContext]=useState<ProductFamily>()
  const [attributes,setAttributes]=useState<Attribute[]>([]),[filters,setFilters]=useState<Record<string,string>>({})
  const [open,setOpen]=useState(false),[error,setError]=useState(''),[loading,setLoading]=useState(true)
  const family=familyId||search.get('family')||'',admin=user?.role==='ADMIN'||user?.role==='SUPER_ADMIN'
  useEffect(()=>{let live=true;setLoading(true);const timer=window.setTimeout(()=>{
    const params=new URLSearchParams({workspace:workspace.toUpperCase(),q:query,page:String(page)});if(family)params.set('family_id',family);if(Object.keys(filters).length)params.set('filters',JSON.stringify(filters))
    Promise.all([api<{items:Model[];pages:number;total:number}>(`/api/v1/product-models?${params}`),familyChoices(workspace.toUpperCase())]).then(([m,f])=>{if(live){setModels(m.items);setPages(m.pages);setTotal(m.total);setFamilies(f.items);setError('')}}).catch(e=>{if(live)setError(e.message)}).finally(()=>{if(live)setLoading(false)})
  },query?250:0);return()=>{live=false;clearTimeout(timer)}},[workspace,query,family,page,filters])
  useEffect(()=>{setFilters({});if(family)api<Attribute[]>(`/api/v1/product-families/${family}/attributes`).then(a=>setAttributes(a.filter(x=>x.filterable))).catch(e=>setError(e.message));else setAttributes([])},[family])
  useEffect(()=>{let live=true;setFamilyContext(undefined);if(family)api<ProductFamily>(`/api/v1/product-families/${family}`).then(value=>{if(live)setFamilyContext(value)}).catch(e=>{if(live)setError(e.message)});return()=>{live=false}},[family])
  return <><PageTitle title="Product Catalogue" subtitle={`${total} product models · choose a model to see its sellable SKUs`} actions={admin?<Button onClick={()=>setOpen(true)}>+ Add Product</Button>:undefined}/>
    <nav className="catalogue-view-switch" aria-label="Catalogue view"><span aria-current="page">Product models</span><Link to={`/app/${workspace}/products`}>Product families</Link></nav>
    {familyContext&&<Card className="pim-family-context"><ProductImage family={familyContext} size={96}/><div><small>{familyContext.category} · {familyContext.brand}</small><h2>{familyContext.name}</h2><p>{familyContext.short_description||'Choose a product model to explore its exact variants.'}</p><Status value={familyContext.status}/></div></Card>}
    {error&&<Notice kind="error">{error}</Notice>}
    <Card className="pim-toolbar"><input aria-label="Search models" placeholder="Search model, SKU, brand, or family" value={query} onChange={e=>{setQuery(e.target.value);setPage(1)}}/><select aria-label="Family filter" value={family} onChange={e=>{if(familyId)nav(`/app/${workspace}/products/models${e.target.value?`?family=${e.target.value}`:''}`);else setSearch(e.target.value?{family:e.target.value}:{});setPage(1)}}><option value="">All families</option>{families.map(f=><option key={f.id} value={f.id}>{f.name}</option>)}</select>{admin&&<Link to={`/app/${workspace}/products/advanced`}>Advanced editor & families</Link>}{admin&&<Link to={`/app/${workspace}/catalogue/specifications`}>Specifications & imports</Link>}</Card>
    {family&&attributes.length>0&&<Card className="pim-toolbar">{attributes.map(a=><label key={a.id}>{a.label}{a.allowed_values.length?<select aria-label={`Filter ${a.label}`} value={filters[a.spec_key]||''} onChange={e=>{setFilters(f=>{const next={...f};if(e.target.value)next[a.spec_key]=e.target.value;else delete next[a.spec_key];return next});setPage(1)}}><option value="">Any</option>{a.allowed_values.map(v=><option key={v}>{v}</option>)}</select>:<input aria-label={`Filter ${a.label}`} placeholder={a.unit?`Value (${a.unit})`:'Value'} value={filters[a.spec_key]||''} onChange={e=>{setFilters(f=>{const next={...f};if(e.target.value)next[a.spec_key]=e.target.value;else delete next[a.spec_key];return next});setPage(1)}}/>}</label>)}</Card>}
    {loading?<p>Loading models…</p>:!models.length?<Empty text="No product models found"/>:<div className="pim-model-grid">{models.map(m=><Link className="pim-model-card card" key={m.id} to={`/app/${workspace}/product-models/${m.id}?advanced=1`}><div className="pim-model-image">{m.primary_image_url?<AuthenticatedImage src={m.primary_image_url} alt={m.name}/>:<span>No image attached</span>}</div><div><Status value={m.status}/><h2>{m.model_number}</h2><p>{m.name}</p><small>{m.family_name} · {m.variant_count} variants</small><div className="pim-axis-summary">{Object.entries(m.variation_summary||{}).slice(0,4).map(([key,values])=><div key={key}>{key.replaceAll('_',' ')}: {values.join(' | ')}</div>)}</div>{m.price_min!==undefined&&<strong>{money(m.price_min)}{m.price_max!==m.price_min?` – ${money(m.price_max)}`:''}</strong>}</div></Link>)}</div>}
    <div className="pim-pagination"><Button variant="secondary" disabled={page===1} onClick={()=>setPage(p=>p-1)}>Previous</Button><span>Page {page} of {pages}</span><Button variant="secondary" disabled={page===pages} onClick={()=>setPage(p=>p+1)}>Next</Button></div>
    {open&&<QuickCreate workspace={workspace.toUpperCase()} onClose={()=>setOpen(false)} onSaved={id=>nav(`/app/${workspace}/product-models/${id}?advanced=1`)}/>}
  </>
}
