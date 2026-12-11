import {RoomEditor} from '../components/RoomEditor'
import {projectCan} from '../app/application'
import {useEffect,useState} from 'react'
import {Download,Plus} from 'lucide-react'
import {useNavigate,useParams} from 'react-router-dom'
import {api,receiveServerFile} from '../api/client'
import {Breadcrumbs,Button,Card,Empty,Notice,PageTitle,Status} from '../components/UI'
import type {MainBoard} from '../types'

type FloorRoom={id:string;parent_room_id?:string|null;name:string;room_type?:string|null;area?:number|null;occupancy?:number|null;notes?:string|null;status:string}
type FloorData={permissions:string[];project_id:string;building:{id:string;name:string};floor:{id:string;name:string;sort_order:number;status:string};rooms:FloorRoom[];main_boards:MainBoard[];product_summary:{unique_products:number;total_quantity:number}}

export default function FloorDetailPage(){
  const {workspace='lighting',customerId,id:projectId,buildingId,floorId}=useParams()
  const navigate=useNavigate()
  const [createParent,setCreateParent]=useState<string|undefined>()
  const [createOpen,setCreateOpen]=useState(false)
  const [data,setData]=useState<FloorData>(),[error,setError]=useState<string>()
  const load=()=>api<FloorData>(`/api/v1/projects/${projectId}/buildings/${buildingId}/floors/${floorId}`).then(setData).catch(e=>setError(e.message))
  useEffect(()=>{setData(undefined);void load()},[projectId,buildingId,floorId,workspace])
  if(!data)return error?<Notice kind="error">{error}</Notice>:<div className="loading">Loading floor…</div>
  const base=customerId?`/app/${workspace}/customers/${customerId}/projects/${projectId}`:`/app/${workspace}/projects/${projectId}`
  const roots=data.rooms.filter(room=>!room.parent_room_id)
  const openRoom=(room:FloorRoom)=>navigate(`${base}/buildings/${buildingId}/floors/${floorId}/rooms/${room.id}`)
  const createRoom=(parentId?:string)=>{setCreateParent(parentId);setCreateOpen(true)}
  return <>
    <Breadcrumbs items={[{label:'Project',to:base},{label:data.building.name,to:`${base}/buildings/${buildingId}`},{label:data.floor.name}]}/>
    <PageTitle title={data.floor.name} subtitle={`${data.building.name} · Floor ${data.floor.sort_order+1}`} badge={data.floor.status} actions={<>{projectCan(data.permissions,'rooms.manage')&&<Button onClick={()=>createRoom()}><Plus size={16}/> Create Main Room</Button>}<Button variant="secondary" onClick={()=>receiveServerFile(`/api/v1/projects/${projectId}/buildings/${buildingId}/floors/${floorId}/sheet.pdf?workspace=${workspace.toUpperCase()}`,'download').catch(e=>setError(e.message))}><Download size={16}/> Floor Sheet</Button></>}/>
    {error&&<Notice kind="error">{error}</Notice>}
    <div className="detail-kpis"><Card><small>Rooms</small><h3>{data.rooms.length}</h3></Card><Card><small>Main boards</small><h3>{data.main_boards.reduce((sum,x)=>sum+x.quantity,0)}</h3></Card><Card><small>Unique products</small><h3>{data.product_summary.unique_products}</h3></Card><Card><small>Total quantity</small><h3>{data.product_summary.total_quantity}</h3></Card></div>
    <Card><h2>Rooms</h2>{!roots.length?<Empty text="No active rooms on this floor."/>:<div className="floor-room-tree">{roots.map(room=><section className="floor-room-group" key={room.id}>
      <div className="floor-main-room-row"><button className="building-room-card" type="button" onClick={()=>openRoom(room)}><div className="room-card-title"><span><b>{room.name}</b><small>{room.room_type||'Main room'}</small></span><Status value={room.status}/></div><div className="room-card-meta"><span>{room.area??'—'}<small>Area m²</small></span><span>{room.occupancy??'—'}<small>Occupancy</small></span></div></button>{projectCan(data.permissions,'rooms.manage')&&<Button variant="secondary" onClick={()=>createRoom(room.id)}><Plus size={15}/> Add Inside</Button>}</div>
      <div className="floor-child-rooms">{data.rooms.filter(child=>child.parent_room_id===room.id).map(child=><button className="building-room-card child-building-room" type="button" key={child.id} onClick={()=>openRoom(child)}><div className="room-card-title"><span><b>{child.name}</b><small>Inside {room.name} · {child.room_type||'Child space'}</small></span><Status value={child.status}/></div><div className="room-card-meta"><span>{child.area??'—'}<small>Area m²</small></span><span>{child.occupancy??'—'}<small>Occupancy</small></span></div></button>)}</div>
    </section>)}</div>}</Card>
    <Card><h2>Main boards</h2>{!data.main_boards.length?<Empty text="No active main boards on this floor."/>:<div className="compact-list">{data.main_boards.map(board=><div key={board.id}><span><b>{board.name}</b><small>{board.code||'No code'} · {board.board_type} · {board.system}</small></span><strong>× {board.quantity}</strong></div>)}</div>}</Card>
    {createOpen&&<RoomEditor floorId={floorId!} parentRooms={data.rooms} defaultParentId={createParent} onClose={()=>setCreateOpen(false)} onSaved={load}/>} 
  </>
}
