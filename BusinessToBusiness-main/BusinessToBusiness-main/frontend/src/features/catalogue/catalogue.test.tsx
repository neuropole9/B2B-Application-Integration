// @vitest-environment jsdom
import {useState} from 'react'
import {cleanup,render,screen,waitFor} from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import {afterEach,beforeEach,expect,it,vi} from 'vitest'
import {AttributeFields} from './AttributeFields'
import QuickCreate from './QuickCreate'
import VariantGenerator from './VariantGenerator'
import type {Attribute,Model} from './types'
const mocks=vi.hoisted(()=>({api:vi.fn(),post:vi.fn(),patch:vi.fn()}))
vi.mock('../../api/client',()=>mocks)
const attribute=(key:string,type='text',axis=false):Attribute=>({id:key,attribute_id:key,spec_key:key,label:key,data_type:type,
  allowed_units:[],allowed_values:[],required:false,group_name:'GENERAL',sort_order:0,variation_axis:axis,filterable:true,default_value:null,comparable:true,show_in_catalogue:true,show_in_quotation_pdf:true,show_in_project_book:true,show_in_technical_pdf:true})
const attributes=[attribute('input_voltage'),attribute('wattage','number',true),{...attribute('body_color','single_select',true),allowed_values:['White','Black']}]
const model={id:'model',family_id:'family',name:'Downlight',model_number:'DLP1',variation_axes:['wattage'],sku_template:'{MODEL}-{WATTAGE}',
  variants:[],attributes,common_specs:{},media:[]} as unknown as Model
beforeEach(()=>{mocks.api.mockImplementation((path:string)=>Promise.resolve(path.includes('/attributes')?attributes:path.includes('/categories')?[{id:'category',name:'Lighting'}]:path.includes('/product-families')?{items:[{id:'family',name:'Downlight family',category_id:'category'}]}:model));mocks.patch.mockResolvedValue(model);mocks.post.mockImplementation((path:string)=>Promise.resolve(path.includes('generate-variants')?{variants:[{signature:'a',sku:'DLP1-6',specs:{wattage:6},exists:false},{signature:'b',sku:'DLP1-9',specs:{wattage:9},exists:false}]}:model))})
afterEach(()=>{cleanup();vi.clearAllMocks()})
it('keeps focus and the same input node through realistic dynamic specification typing',async()=>{
  function Form(){const [values,setValues]=useState<Record<string,unknown>>({});return <AttributeFields attributes={attributes} values={values} onChange={(key,v)=>setValues(x=>({...x,[key]:v}))}/>}
  render(<Form/>);const user=userEvent.setup(),input=screen.getByLabelText('input_voltage')
  await user.type(input,'220-240V AC / 50-60Hz')
  expect(document.activeElement).toBe(input);expect(screen.getByLabelText('input_voltage')).toBe(input)
  expect((input as HTMLInputElement).value).toBe('220-240V AC / 50-60Hz')
})
it('loads only the selected family template and does not create anything while entering common values',async()=>{
  render(<QuickCreate workspace="LIGHTING" onClose={()=>{}} onSaved={()=>{}}/>);const user=userEvent.setup()
  await user.selectOptions(await screen.findByLabelText('Family'),'family')
  await user.type(screen.getByLabelText('Product name'),'Downlight');await user.type(screen.getByLabelText('Model number'),'DLP1')
  await user.click(screen.getByRole('button',{name:'Continue'}));await screen.findByLabelText('input_voltage')
  await user.type(screen.getByLabelText('input_voltage'),'220-240V AC')
  expect(mocks.api).toHaveBeenCalledWith('/api/v1/product-families/family/attributes');expect(mocks.post).not.toHaveBeenCalled()
  await user.click(screen.getByRole('button',{name:'Continue'}));expect(screen.getByLabelText('Multiple sellable variants')).toBeTruthy()
})
it('previews combinations, permits deselection and manual SKU, and commits only on explicit generation',async()=>{
  const saved=vi.fn().mockResolvedValue(undefined);render(<VariantGenerator model={model} onSaved={saved}/>);const user=userEvent.setup()
  await user.click(screen.getByRole('button',{name:'Add variants'}));await user.type(screen.getByLabelText('wattage choices (comma separated)'),'6,9')
  await user.click(screen.getByRole('button',{name:'Preview combinations'}));await screen.findByLabelText('Generate DLP1-6')
  expect(mocks.post.mock.calls[0][1].commit).toBeUndefined()
  await user.click(screen.getByLabelText('Generate DLP1-9'));const sku=screen.getByLabelText('Generated SKU DLP1-6');await user.clear(sku);await user.type(sku,'MANUAL-6W')
  await user.click(screen.getByRole('button',{name:'Generate 1 SKUs'}));await waitFor(()=>expect(saved).toHaveBeenCalled())
  expect(mocks.post).toHaveBeenLastCalledWith('/api/v1/product-models/model/generate-variants',{axes:{wattage:['6','9']},commit:true,selected:['a'],sku_overrides:{a:'MANUAL-6W'}})
})
it('shows a field validation error without discarding generator values',async()=>{
  mocks.post.mockRejectedValue(new Error('specs.wattage: Enter a valid number'))
  render(<VariantGenerator model={model} onSaved={async()=>{}}/>);const user=userEvent.setup()
  await user.click(screen.getByRole('button',{name:'Add variants'}));const input=screen.getByLabelText('wattage choices (comma separated)');await user.type(input,'six')
  await user.click(screen.getByRole('button',{name:'Preview combinations'}));await screen.findByText('specs.wattage: Enter a valid number');expect((input as HTMLInputElement).value).toBe('six')
})
