import {Copy,DoorOpen,Layers3,Plus,Trash2} from 'lucide-react'
import {Button,Card,Modal} from '../../components/UI'
import {useState} from 'react'
import type {WizardData,WizardFloor,WizardRoom} from './inquiryWizard.types'
import {key,newRoom} from './inquiryWizard.types'

export default function StepProjectStructure({data,setData}:{data:WizardData;setData:(d:WizardData)=>void}){
  const [deleteFloor,setDeleteFloor]=useState<number|null>(null)
  const setFloors=(floors:WizardFloor[])=>setData({...data,floors})
  const patchFloor=(fi:number,patch:Partial<WizardFloor>)=>setFloors(data.floors.map((f,i)=>i===fi?{...f,...patch}:f))
  const patchRoom=(fi:number,roomKey:string,patch:Partial<WizardRoom>)=>patchFloor(fi,{rooms:data.floors[fi].rooms.map(room=>room.key===roomKey?{...room,...patch}:room)})
  const addFloor=()=>setFloors([...data.floors,{key:key(),name:`Floor ${data.floors.length}`,rooms:[newRoom('Room 1')]}])
  const removeRoom=(fi:number,room:WizardRoom)=>{
    const floor=data.floors[fi]
    const roots=floor.rooms.filter(item=>!item.parent_key)
    if(!room.parent_key&&roots.length<=1)return
    patchFloor(fi,{rooms:floor.rooms.filter(item=>item.key!==room.key&&item.parent_key!==room.key)})
  }
  const duplicateRoom=(fi:number,room:WizardRoom)=>{
    const floor=data.floors[fi]
    const copy={...room,id:undefined,key:key(),name:`${room.name} Copy`,requirements:room.requirements.map(item=>({...item}))}
    const index=floor.rooms.findIndex(item=>item.key===room.key)
    patchFloor(fi,{rooms:[...floor.rooms.slice(0,index+1),copy,...floor.rooms.slice(index+1)]})
  }
  const addChild=(fi:number,parent:WizardRoom)=>{
    const floor=data.floors[fi]
    const children=floor.rooms.filter(room=>room.parent_key===parent.key)
    const last=children.at(-1)
    const insertAfter=last?floor.rooms.findIndex(room=>room.key===last.key):floor.rooms.findIndex(room=>room.key===parent.key)
    const child=newRoom(`Room ${children.length+1}`,parent.key)
    patchFloor(fi,{rooms:[...floor.rooms.slice(0,insertAfter+1),child,...floor.rooms.slice(insertAfter+1)]})
  }
  const roomEditor=(floor:WizardFloor,fi:number,room:WizardRoom,index:number,child=false)=><article className={`room-editor${child?' child-room-editor':''}`} key={room.key}>
    <div className="room-editor-title">
      <div className="room-title-icon"><DoorOpen size={17}/></div><div><small>{child?'Child space':`Room ${index+1}`}</small><b>{room.name||'Unnamed room'}</b></div>
      <div className="room-card-actions">
        {!child&&<button type="button" title="Add room inside" onClick={()=>addChild(fi,room)}><Plus size={15}/></button>}
        <button type="button" title="Duplicate room" onClick={()=>duplicateRoom(fi,room)}><Copy size={15}/></button>
        {(child||floor.rooms.filter(item=>!item.parent_key).length>1)&&<button type="button" title="Delete room" className="danger-icon" onClick={()=>removeRoom(fi,room)}><Trash2 size={15}/></button>}
      </div>
    </div>
    <div className="form-grid two room-fields">
      <label>Room Name *<input value={room.name} onChange={e=>patchRoom(fi,room.key,{name:e.target.value})}/></label>
      <label>Room Type<input placeholder="Bedroom, toilet, balcony..." value={room.room_type||''} onChange={e=>patchRoom(fi,room.key,{room_type:e.target.value})}/></label>
      <label>Area (sq. ft.)<input type="number" min="0" placeholder="0" value={room.area??''} onChange={e=>patchRoom(fi,room.key,{area:e.target.value?Number(e.target.value):undefined})}/></label>
      <label>Occupancy<input type="number" min="0" placeholder="0" value={room.occupancy??''} onChange={e=>patchRoom(fi,room.key,{occupancy:e.target.value?Number(e.target.value):undefined})}/></label>
      <label className="span-2">Notes<textarea placeholder="Optional room notes" value={room.notes||''} onChange={e=>patchRoom(fi,room.key,{notes:e.target.value})}/></label>
    </div>
  </article>

  return <>
    <Card className="wizard-surface structure-surface">
      <div className="wizard-surface-head">
        <div><span className="eyebrow">Step 2 of 5</span><h2>Project Structure</h2><p>Create floors, main rooms, and child spaces such as toilets, wardrobes, balconies, or lounges.</p></div>
        <Button onClick={addFloor}><Plus size={17}/> Add Floor</Button>
      </div>
      <div className="floor-editor-list">
        {data.floors.map((floor,fi)=>{const roots=floor.rooms.filter(room=>!room.parent_key);return <section className="floor-editor" key={floor.key}>
          <div className="floor-editor-head">
            <div className="floor-order"><Layers3 size={19}/><span>Floor {fi+1}</span></div>
            <label className="floor-name-field"><span>Floor Name</span><input value={floor.name} onChange={e=>patchFloor(fi,{name:e.target.value})}/></label>
            <span className="count-badge"><DoorOpen size={15}/>{roots.length} main · {floor.rooms.length-roots.length} inside</span>
            {data.floors.length>1&&<Button variant="danger" className="compact-button" onClick={()=>setDeleteFloor(fi)}><Trash2 size={15}/> Delete Floor</Button>}
          </div>
          <div className="room-editor-grid">
            {roots.map((room,ri)=><section className="room-group-editor" key={room.key}>
              {roomEditor(floor,fi,room,ri)}
              <div className="child-room-list">
                {floor.rooms.filter(child=>child.parent_key===room.key).map((child,ci)=>roomEditor(floor,fi,child,ci,true))}
                <button type="button" className="add-child-room" onClick={()=>addChild(fi,room)}><Plus size={16}/><span>Add space inside <b>{room.name||'this room'}</b></span></button>
              </div>
            </section>)}
            <button type="button" className="add-room-card" onClick={()=>patchFloor(fi,{rooms:[...floor.rooms,newRoom(`Room ${roots.length+1}`)]})}><span><Plus size={21}/></span><b>Add Main Room</b><small>Create another room on {floor.name}</small></button>
          </div>
        </section>})}
      </div>
    </Card>
    <Modal open={deleteFloor!==null} title="Remove floor?" onClose={()=>setDeleteFloor(null)} footer={<><Button variant="secondary" onClick={()=>setDeleteFloor(null)}>Cancel</Button><Button variant="danger" onClick={()=>{if(deleteFloor!==null)setFloors(data.floors.filter((_,i)=>i!==deleteFloor));setDeleteFloor(null)}}>Remove Floor</Button></>}>
      {deleteFloor!==null&&<p>Removing <b>{data.floors[deleteFloor]?.name}</b> will also remove {data.floors[deleteFloor]?.rooms.length||0} rooms and all product requirements assigned to them.</p>}
    </Modal>
  </>
}
